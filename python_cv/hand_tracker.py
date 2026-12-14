"""
hand_tracker.py - MediaPipe 21-Joint Hand Tracker for Spell Arena Duel
======================================================================
- ใช้ MediaPipe HandLandmarker (1.2.3) ตรวจจับมือครบ 21 ข้อต่อ (0-20)
- วาด Skeleton + สีแยกตามนิ้ว + หมายเลขข้อต่อ (กด 'N' เพื่อเปิด/ปิดเลข 0-20)
- ส่งผลลัพธ์ JSON ผ่าน UDP ไปยัง Godot (127.0.0.1:5005)
- รองรับโหมด WebSocket สำหรับต่อ Cloud Arena (Batch 3)

วิธีรัน:
    python hand_tracker.py
    python hand_tracker.py --camera 0 --port 5005
"""

import argparse
import asyncio
import json
import os
import queue
import socket
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import websockets

from gesture_rules import classify_gesture

# สี (BGR) แยกตามกลุ่มข้อต่อของแต่ละนิ้ว (Google Palette)
JOINT_COLORS = {
    0: (244, 133, 66),   # Wrist - Google Blue (#4285F4)
    1: (4, 188, 251), 2: (4, 188, 251), 3: (4, 188, 251), 4: (4, 188, 251),          # Thumb - Google Yellow (#FBBC04)
    5: (83, 168, 52), 6: (83, 168, 52), 7: (83, 168, 52), 8: (83, 168, 52),          # Index - Google Green (#34A853)
    9: (244, 133, 66), 10: (244, 133, 66), 11: (244, 133, 66), 12: (244, 133, 66),  # Middle - Google Blue (#4285F4)
    13: (53, 67, 234), 14: (53, 67, 234), 15: (53, 67, 234), 16: (53, 67, 234),     # Ring - Google Red (#EA4335)
    17: (235, 175, 110), 18: (235, 175, 110), 19: (235, 175, 110), 20: (235, 175, 110), # Pinky - Soft Sky Blue
}

# สี Action สำหรับพื้นหลังโทนสว่าง (BGR)
ACTION_COLORS = {
    "IDLE": (104, 99, 95),      # Slate Gray (#5F6368)
    "ATTACK": (53, 67, 234),    # Google Red (#EA4335)
    "SHIELD": (232, 115, 26),   # Google Blue (#1A73E8)
    "DODGE": (72, 148, 30),     # Google Green (#1E8E3E)
    "ULTIMATE": (0, 140, 227),  # Google Amber (#E37400 - เข้มขึ้นเพื่อให้อ่านชัดบนพื้นสว่าง)
}

HAND_CONNECTIONS = [
    (c.start, c.end) for c in vision.HandLandmarksConnections.HAND_CONNECTIONS
]


def draw_21_joints(frame, landmarks, show_ids: bool = True) -> None:
    """วาดเส้นเชื่อมและจุดข้อต่อทั้ง 21 จุดลงบนภาพ OpenCV"""
    h, w, _ = frame.shape

    # วาดเส้นเชื่อมโครงกระดูกมือ
    for start_idx, end_idx in HAND_CONNECTIONS:
        p1 = landmarks[start_idx]
        p2 = landmarks[end_idx]
        x1, y1 = int(p1.x * w), int(p1.y * h)
        x2, y2 = int(p2.x * w), int(p2.y * h)
        cv2.line(frame, (x1, y1), (x2, y2), (220, 220, 220), 2, cv2.LINE_AA)

    # วาดจุด 0 - 20 แยกสี
    for idx, lm in enumerate(landmarks):
        cx, cy = int(lm.x * w), int(lm.y * h)
        color = JOINT_COLORS.get(idx, (255, 255, 255))
        radius = 6 if idx in (0, 4, 8, 12, 16, 20) else 4
        cv2.circle(frame, (cx, cy), radius, color, -1, cv2.LINE_AA)
        cv2.circle(frame, (cx, cy), radius + 1, (20, 20, 20), 1, cv2.LINE_AA)

        if show_ids:
            cv2.putText(
                frame,
                str(idx),
                (cx + 6, cy - 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.38,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )


def _load_thai_font(size: int = 24) -> Optional[ImageFont.FreeTypeFont]:
    """โหลดฟอนต์ที่รองรับภาษาไทย + อังกฤษบน Windows/Linux"""
    candidates = [
        r"C:\Windows\Fonts\leelawui.ttf",
        r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/usr/share/fonts/truetype/tlwg/Waree.ttf",
    ]
    for font_path in candidates:
        if os.path.exists(font_path):
            try:
                return ImageFont.truetype(font_path, size=size)
            except Exception:
                pass
    return None


_HUD_FONT = _load_thai_font(24)


def _draw_utf8_text(frame, text: str, pos: tuple[int, int], bgr_color: tuple[int, int, int]) -> None:
    """วาดข้อความที่รองรับทั้งไทยและอังกฤษลงบนภาพ OpenCV"""
    if _HUD_FONT is None:
        cv2.putText(frame, text, (pos[0], pos[1] + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.72, bgr_color, 2, cv2.LINE_AA)
        return
    rgb_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(rgb_img)
    rgb_color = (bgr_color[2], bgr_color[1], bgr_color[0])
    draw.text(pos, text, font=_HUD_FONT, fill=rgb_color)
    frame[:] = cv2.cvtColor(np.array(rgb_img), cv2.COLOR_RGB2BGR)


def draw_split_panels(
    frame,
    move_dir: str,
    action: str,
    left_detected: bool = False,
    right_detected: bool = False,
) -> None:
    """
    แบ่งพื้นที่หน้าจอกล้องเป็น 2 ฝั่งชัดเจน:
    - ฝั่งซ้าย (0 .. w/2) : มือซ้าย บังคับทิศทาง 4 โซน (UP / DOWN / LEFT / RIGHT + STOP)
    - ฝั่งขวา (w/2 .. w)  : มือขวา ออกท่าต่อสู้ 4 ท่า (Fist / Palm / 2Fingers / Rock)
    """
    h, w, _ = frame.shape
    mid_x = w // 2
    top_y = 108
    bot_y = h - 34

    line_col = (247, 210, 174)    # Soft Google Sky-Blue
    active_col = (244, 133, 66)   # Google Blue (#4285F4)
    action_col = ACTION_COLORS.get(action, active_col)

    # เส้นแบ่งครึ่งจอ ซ้าย / ขวา
    cv2.line(frame, (mid_x, top_y), (mid_x, bot_y), active_col, 2, cv2.LINE_AA)

    # ---------------- ฝั่งซ้าย: LEFT HAND (4-ZONE MOVE) ----------------
    lcx = mid_x // 2
    lcy = int(h * 0.56)
    dz_x = int(w * 0.055)
    dz_y = int(h * 0.075)

    # เส้นทแยง X-cross เฉพาะในครึ่งซ้าย
    cv2.line(frame, (0, top_y), (lcx - dz_x, lcy - dz_y), line_col, 1, cv2.LINE_AA)
    cv2.line(frame, (mid_x, top_y), (lcx + dz_x, lcy - dz_y), line_col, 1, cv2.LINE_AA)
    cv2.line(frame, (0, bot_y), (lcx - dz_x, lcy + dz_y), line_col, 1, cv2.LINE_AA)
    cv2.line(frame, (mid_x, bot_y), (lcx + dz_x, lcy + dz_y), line_col, 1, cv2.LINE_AA)

    # กรอบหยุดตรงกลางฝั่งซ้าย (STOP / CENTER)
    center_border = active_col if (left_detected and move_dir == "CENTER") else line_col
    cv2.rectangle(frame, (lcx - dz_x, lcy - dz_y), (lcx + dz_x, lcy + dz_y), center_border, 2)
    cv2.putText(
        frame,
        "STOP",
        (lcx - 21, lcy + 5),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        center_border,
        1,
        cv2.LINE_AA,
    )

    zones = [
        ("UP", (lcx - 16, top_y + 48)),
        ("DOWN", (lcx - 28, bot_y - 16)),
        ("LEFT", (16, lcy + 6)),
        ("RIGHT", (mid_x - 74, lcy + 6)),
    ]
    for zname, pos in zones:
        is_on = left_detected and (move_dir == zname)
        col = active_col if is_on else (175, 168, 160)
        thickness = 2 if is_on else 1
        cv2.putText(frame, zname, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.62, col, thickness, cv2.LINE_AA)

    # ป้ายหัวข้อฝั่งซ้าย
    left_badge_bg = (244, 133, 66) if left_detected else (252, 243, 234)
    left_badge_fg = (255, 255, 255) if left_detected else (104, 99, 95)
    cv2.rectangle(frame, (12, top_y + 8), (228, top_y + 34), left_badge_bg, -1)
    cv2.rectangle(frame, (12, top_y + 8), (228, top_y + 34), active_col, 1)
    cv2.putText(
        frame,
        "LEFT HAND : DIRECTION",
        (20, top_y + 26),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        left_badge_fg,
        1,
        cv2.LINE_AA,
    )

    # ---------------- ฝั่งขวา: RIGHT HAND (4 POSES) ----------------
    right_badge_bg = action_col if right_detected else (252, 243, 234)
    right_badge_fg = (255, 255, 255) if right_detected else (104, 99, 95)
    cv2.rectangle(frame, (mid_x + 12, top_y + 8), (mid_x + 228, top_y + 34), right_badge_bg, -1)
    cv2.rectangle(frame, (mid_x + 12, top_y + 8), (mid_x + 228, top_y + 34), action_col, 1)
    cv2.putText(
        frame,
        "RIGHT HAND : 4 POSES",
        (mid_x + 20, top_y + 26),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        right_badge_fg,
        1,
        cv2.LINE_AA,
    )

    # กรอบเล็งวางมือขวา
    r_pad_x, r_pad_y = 44, 46
    r_border = action_col if right_detected else line_col
    cv2.rectangle(
        frame,
        (mid_x + r_pad_x, top_y + r_pad_y),
        (w - r_pad_x, bot_y - 34),
        r_border,
        2 if right_detected else 1,
    )

    # สรุป 4 ท่าสั้นๆ ใต้กรอบฝั่งขวา
    cv2.putText(
        frame,
        "1:Fist(Atk)  2:Palm(Shield)  3:2Fingers(Dodge)  4:Rock(Ult)",
        (mid_x + 14, bot_y - 10),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.44,
        (95, 90, 86),
        1,
        cv2.LINE_AA,
    )


def draw_hud(frame, result: Dict[str, Any], hands_count: int, fps: float, show_ids: bool, target_str: str) -> None:
    """วาดแถบข้อมูล Gesture และสถานะนิ้วบนหน้าจอ (Google Light Sky-Blue Style)"""
    h, w, _ = frame.shape
    action = result["action"]
    move_name = result["move_name"]
    move_dir = result.get("move_dir", "CENTER")
    left_detected = bool(result.get("left_detected", False))
    right_detected = bool(result.get("right_detected", False))
    fingers = result["fingers"]
    color = ACTION_COLORS.get(action, (36, 33, 32))

    draw_split_panels(frame, move_dir, action, left_detected, right_detected)

    # พื้นหลังโปร่งแสงโทนสว่าง ฟ้าอ่อน (#F0F7FF ในรูปแบบ BGR)
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 108), (255, 247, 240), -1)
    cv2.rectangle(overlay, (0, h - 34), (w, h), (255, 247, 240), -1)
    cv2.addWeighted(overlay, 0.84, frame, 0.16, 0, frame)

    # เส้นคั่นสีฟ้า Google ด้านล่างแถบบน
    cv2.line(frame, (0, 108), (w, 108), (247, 210, 174), 2)
    cv2.line(frame, (0, h - 34), (w, h - 34), (247, 210, 174), 1)

    # แถบสี Google 4 สีเล็กๆ มุมซ้ายบน
    google_bar = [(244, 133, 66), (53, 67, 234), (4, 188, 251), (83, 168, 52)]
    for idx, bar_color in enumerate(google_bar):
        cv2.rectangle(frame, (idx * (w // 4), 0), ((idx + 1) * (w // 4), 4), bar_color, -1)

    _draw_utf8_text(
        frame,
        f"L-MOVE: {move_dir}   |   R-POSE: {action} ({move_name})",
        (16, 12),
        color,
    )

    finger_names = ["T", "I", "M", "R", "P"]
    for i, (fname, state) in enumerate(zip(finger_names, fingers)):
        bx = 18 + i * 54
        by = 52
        fill = (244, 133, 66) if state == 1 else (250, 240, 232)  # Google Blue vs Soft Light Blue
        border = (232, 115, 26) if state == 1 else (228, 206, 185)
        text_color = (255, 255, 255) if state == 1 else (104, 99, 95)

        cv2.rectangle(frame, (bx, by), (bx + 44, by + 36), fill, -1)
        cv2.rectangle(frame, (bx, by), (bx + 44, by + 36), border, 1)
        cv2.putText(
            frame,
            f"{fname}:{state}",
            (bx + 6, by + 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            text_color,
            1,
            cv2.LINE_AA,
        )

    cv2.putText(
        frame,
        f"Hands: {hands_count} | FPS: {fps:.0f} | Target: {target_str}",
        (302, 76),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (95, 90, 86),
        1,
        cv2.LINE_AA,
    )

    cv2.putText(
        frame,
        f"[N] Joint IDs: {'ON' if show_ids else 'OFF'}   [Q/ESC] Quit",
        (16, h - 11),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (95, 90, 86),
        1,
        cv2.LINE_AA,
    )


class WebSocketBroadcaster:
    """ส่ง JSON payload ผ่าน WebSocket แบบ Non-blocking สำหรับ Cloud Arena"""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue(maxsize=1)
        self._stop_event = threading.Event()
        self.connected = False
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def send(self, payload_json: str) -> None:
        """อัปเดต payload ล่าสุด (ทิ้งอันเก่าถ้าส่งไม่ทัน เพื่อไม่ให้ FPS กล้องตก)"""
        if self._stop_event.is_set():
            return
        try:
            self._queue.get_nowait()
        except queue.Empty:
            pass
        try:
            self._queue.put_nowait(payload_json)
        except queue.Full:
            pass

    def close(self) -> None:
        self._stop_event.set()
        self.send("")  # wake up worker
        self._thread.join(timeout=1.5)

    def _run_loop(self) -> None:
        asyncio.run(self._async_worker())

    async def _async_worker(self) -> None:
        while not self._stop_event.is_set():
            try:
                async with websockets.connect(self.ws_url, ping_interval=20, open_timeout=5) as ws:
                    self.connected = True
                    print(f"[Cloud WS] Connected to {self.ws_url}")
                    while not self._stop_event.is_set():
                        try:
                            msg = self._queue.get(timeout=0.05)
                        except queue.Empty:
                            await asyncio.sleep(0.005)
                            continue
                        if not msg:
                            continue
                        await ws.send(msg)
            except Exception as exc:
                self.connected = False
                if not self._stop_event.is_set():
                    print(f"[Cloud WS] Reconnecting ({exc})...")
                    await asyncio.sleep(2.0)
        self.connected = False


def create_landmarker(model_path: str, num_hands: int = 2) -> vision.HandLandmarker:
    """สร้าง MediaPipe HandLandmarker ในโหมด VIDEO"""
    if not os.path.exists(model_path):
        raise FileNotFoundError(
            f"ไม่พบไฟล์โมเดลที่: {model_path}\n"
            "กรุณาตรวจสอบว่ามี hand_landmarker.task อยู่ในโฟลเดอร์ models/"
        )

    base_options = mp_python.BaseOptions(model_asset_path=model_path)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_hands=num_hands,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.5,
    )
    return vision.HandLandmarker.create_from_options(options)


def run_tracker(args: argparse.Namespace) -> None:
    default_model = str(Path(__file__).resolve().parent / "models" / "hand_landmarker.task")
    model_path = args.model or default_model

    landmarker = create_landmarker(model_path, num_hands=2)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_target = (args.host, args.port)
    video_target = (args.host, args.video_port) if args.video_port > 0 else None
    ws_client = WebSocketBroadcaster(args.ws) if args.ws else None

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"ไม่สามารถเปิดกล้อง index={args.camera} ได้")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    show_ids = True
    prev_time = time.perf_counter()
    start_time = prev_time

    print(f"[Tracker] Started! Sending UDP JSON to {args.host}:{args.port}")
    if ws_client:
        print(f"[Tracker] Cloud WebSocket enabled -> {args.ws} (Room: {args.room})")
    print("[Tracker] Press 'N' to toggle 21-joint numbers, 'Q' or 'ESC' to quit.")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            # Flip เหมือนกระจกเพื่อให้คุมง่าย
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            now = time.perf_counter()
            timestamp_ms = int((now - start_time) * 1000)
            detection_result = landmarker.detect_for_video(mp_image, timestamp_ms)

            hands_data: List[Dict[str, Any]] = []
            if detection_result.hand_landmarks:
                for i, lm_list in enumerate(detection_result.hand_landmarks):
                    label = "Unknown"
                    if detection_result.handedness and i < len(detection_result.handedness):
                        label = detection_result.handedness[i][0].category_name
                    hands_data.append({"landmarks": lm_list, "label": label})
                    draw_21_joints(frame, lm_list, show_ids=show_ids)

            gesture_info = classify_gesture(hands_data)

            payload = {
                "hand_detected": len(hands_data) > 0,
                "hands_count": len(hands_data),
                "player": args.player,
                "room": args.room,
                "action": gesture_info["action"],
                "move_name": gesture_info["move_name"],
                "spell_type": gesture_info["spell_type"],
                "fingers": gesture_info["fingers"],
                "wrist": gesture_info["wrist"],
                "move_dir": gesture_info["move_dir"],
                "left_detected": gesture_info.get("left_detected", False),
                "right_detected": gesture_info.get("right_detected", False),
            }

            payload_json = json.dumps(payload)
            sock.sendto(payload_json.encode("utf-8"), udp_target)
            if ws_client:
                ws_client.send(payload_json)

            target_str = f"UDP {args.host}:{args.port}"
            if ws_client:
                ws_status = "OK" if ws_client.connected else "..."
                target_str += f" | WS:{ws_status}"

            fps = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now
            draw_hud(
                frame,
                gesture_info,
                len(hands_data),
                fps,
                show_ids,
                target_str,
            )

            # ส่งภาพกล้อง (JPEG ขนาดย่อ) เข้า Godot มุมขวาผ่าน UDP port 5006
            if video_target is not None:
                preview = cv2.resize(frame, (416, 234), interpolation=cv2.INTER_AREA)
                ok_jpg, jpg_buf = cv2.imencode(".jpg", preview, [int(cv2.IMWRITE_JPEG_QUALITY), 68])
                if ok_jpg and len(jpg_buf) < 60000:
                    try:
                        sock.sendto(jpg_buf.tobytes(), video_target)
                    except OSError:
                        pass

            cv2.imshow("GDG KMUTT - 21-Joint Hand Tracker", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            elif key in (ord("n"), ord("N")):
                show_ids = not show_ids

    finally:
        cap.release()
        cv2.destroyAllWindows()
        landmarker.close()
        sock.close()
        if ws_client:
            ws_client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="MediaPipe 21-Joint Hand Tracker (UDP + Cloud WS)")
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="UDP host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5005, help="UDP JSON port (default: 5005)")
    parser.add_argument("--video-port", type=int, default=5006, help="UDP JPEG camera stream port for Godot (default: 5006, 0=off)")
    parser.add_argument("--ws", type=str, default="", help="Optional WebSocket URL for Cloud Arena (e.g. ws://127.0.0.1:8080/ws)")
    parser.add_argument("--player", type=str, default="Player1", help="Player display name")
    parser.add_argument("--room", type=str, default="LOCAL", help="Room code (for Cloud mode)")
    parser.add_argument("--model", type=str, default="", help="Path to hand_landmarker.task")
    args = parser.parse_args()
    run_tracker(args)


if __name__ == "__main__":
    main()
