"""
hand_tracker.py - MediaPipe 21-Joint Hand Tracker for Spell Arena Duel
======================================================================
- ตรวจจับมือครบ 21 ข้อต่อ (0-20) ด้วย MediaPipe HandLandmarker (1.2.3)
- ส่ง JSON ผ่าน UDP (พอร์ต 5005) + ภาพกล้อง JPEG (พอร์ต 5006) ไปยัง Godot
- ส่ง JSON + ภาพกล้อง (Base64 JPEG) ผ่าน WebSocket ไปยัง Web Arena

วิธีรันโหมดซ้อมในเครื่อง (UDP -> Godot):
    python hand_tracker.py

วิธีรันโหมดแข่งออนไลน์ (WebSocket -> Web Arena):
    python hand_tracker.py --ws ws://localhost:8765 --room KMUTT1 --player Cat
"""

import argparse
import base64
import json
import os
import queue
import socket
import threading
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

import gesture_rules
from gesture_rules import classify_gesture

JOINT_COLORS = {
    0: (255, 255, 255),
    1: (0, 200, 255), 2: (0, 200, 255), 3: (0, 200, 255), 4: (0, 200, 255),
    5: (0, 255, 120), 6: (0, 255, 120), 7: (0, 255, 120), 8: (0, 255, 120),
    9: (255, 200, 0), 10: (255, 200, 0), 11: (255, 200, 0), 12: (255, 200, 0),
    13: (255, 100, 200), 14: (255, 100, 200), 15: (255, 100, 200), 16: (255, 100, 200),
    17: (120, 120, 255), 18: (120, 120, 255), 19: (120, 120, 255), 20: (120, 120, 255),
}

ACTION_COLORS = {
    "IDLE": (180, 180, 180),
    "ATTACK": (0, 110, 255),
    "SHIELD": (255, 210, 0),
    "DODGE": (255, 120, 255),
    "ULTIMATE": (0, 255, 255),
}

ACTION_ASCII = {
    "IDLE": "IDLE",
    "ATTACK": "Attack",
    "SHIELD": "Shield (Krao)",
    "DODGE": "Dodge",
    "ULTIMATE": "Ultimate",
}

HAND_CONNECTIONS = [
    (c.start, c.end) for c in vision.HandLandmarksConnections.HAND_CONNECTIONS
]


class WSRelaySender:
    """ส่งข้อมูล Gesture + ภาพกล้องขึ้น WebSocket Relay ใน Background Thread"""

    def __init__(self, ws_url: str, room: str, player: str, player_id: str) -> None:
        self.ws_url = ws_url
        self.room = room
        self.player = player
        self.player_id = player_id
        self.q: queue.Queue = queue.Queue(maxsize=2)
        self.stop_event = threading.Event()
        self.connected = False
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def send(self, payload: Dict[str, Any]) -> None:
        if self.q.full():
            try:
                self.q.get_nowait()
            except queue.Empty:
                pass
        try:
            self.q.put_nowait(payload)
        except queue.Full:
            pass

    def _worker(self) -> None:
        try:
            from websockets.sync.client import connect
        except ImportError:
            print("[WS] ยังไม่ได้ติดตั้ง websockets (ข้ามการส่ง WebSocket)")
            return

        while not self.stop_event.is_set():
            try:
                with connect(self.ws_url, open_timeout=5) as ws:
                    self.connected = True
                    join_msg = {
                        "type": "join",
                        "role": "controller",
                        "room": self.room,
                        "player": self.player,
                        "player_id": self.player_id,
                    }
                    ws.send(json.dumps(join_msg))
                    print(f"[WS] Connected to {self.ws_url} (Room: {self.room}, Player: {self.player})")

                    while not self.stop_event.is_set():
                        try:
                            payload = self.q.get(timeout=0.2)
                            msg = {"type": "gesture", **payload}
                            ws.send(json.dumps(msg))
                        except queue.Empty:
                            continue
            except Exception as exc:
                self.connected = False
                if not self.stop_event.is_set():
                    print(f"[WS] Reconnecting in 2s... ({exc})")
                    time.sleep(2.0)

    def close(self) -> None:
        self.stop_event.set()


def draw_21_joints(frame, landmarks, show_ids: bool = True) -> None:
    h, w, _ = frame.shape
    for start_idx, end_idx in HAND_CONNECTIONS:
        p1, p2 = landmarks[start_idx], landmarks[end_idx]
        cv2.line(frame, (int(p1.x * w), int(p1.y * h)), (int(p2.x * w), int(p2.y * h)), (220, 220, 220), 2, cv2.LINE_AA)

    for idx, lm in enumerate(landmarks):
        cx, cy = int(lm.x * w), int(lm.y * h)
        color = JOINT_COLORS.get(idx, (255, 255, 255))
        radius = 6 if idx in (0, 4, 8, 12, 16, 20) else 4
        cv2.circle(frame, (cx, cy), radius, color, -1, cv2.LINE_AA)
        cv2.circle(frame, (cx, cy), radius + 1, (20, 20, 20), 1, cv2.LINE_AA)
        if show_ids:
            cv2.putText(frame, str(idx), (cx + 6, cy - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1, cv2.LINE_AA)


def draw_hud(frame, result: Dict[str, Any], hands_count: int, fps: float, show_ids: bool, target_str: str) -> None:
    h, w, _ = frame.shape
    action = result["action"]
    fingers = result["fingers"]
    color = ACTION_COLORS.get(action, (255, 255, 255))

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 105), (15, 18, 28), -1)
    cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

    label = ACTION_ASCII.get(action, action)
    cv2.putText(frame, f"MOVE: {label}", (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.88, color, 2, cv2.LINE_AA)

    for i, (fname, state) in enumerate(zip(["T", "I", "M", "R", "P"], fingers)):
        bx, by = 18 + i * 52, 52
        fill = (0, 220, 120) if state == 1 else (60, 60, 75)
        cv2.rectangle(frame, (bx, by), (bx + 42, by + 34), fill, -1)
        cv2.rectangle(frame, (bx, by), (bx + 42, by + 34), (220, 220, 220), 1)
        cv2.putText(frame, f"{fname}:{state}", (bx + 5, by + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (15, 15, 15) if state == 1 else (200, 200, 200), 1, cv2.LINE_AA)

    cv2.putText(frame, f"Hands: {hands_count} | FPS: {fps:.0f} | {target_str}", (295, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 210, 230), 1, cv2.LINE_AA)
    cv2.putText(frame, f"[N] Joint IDs: {'ON' if show_ids else 'OFF'}   [Q/ESC] Quit", (16, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (210, 210, 210), 1, cv2.LINE_AA)


def create_landmarker(model_path: str, num_hands: int = 2) -> vision.HandLandmarker:
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"ไม่พบไฟล์โมเดลที่: {model_path}")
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


def encode_jpeg_bytes(frame, width: int = 426, height: int = 240, quality: int = 55) -> bytes:
    small = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", small, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return buf.tobytes() if ok else b""


def run_tracker(args: argparse.Namespace) -> None:
    ws_url = args.ws or getattr(gesture_rules, "SERVER_URL", "")
    room_code = args.room or getattr(gesture_rules, "ROOM_CODE", "KMUTT1")
    player_name = args.player or getattr(gesture_rules, "PLAYER_NAME", "Player1")
    player_id = args.player_id or getattr(gesture_rules, "PLAYER_ID", "P01")

    default_model = str(Path(__file__).resolve().parent / "models" / "hand_landmarker.task")
    landmarker = create_landmarker(args.model or default_model, num_hands=2)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_target = (args.host, args.port)
    udp_video_target = (args.host, args.video_port)
    ws_sender: Optional[WSRelaySender] = WSRelaySender(ws_url, room_code, player_name, player_id) if ws_url else None

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise RuntimeError(f"ไม่สามารถเปิดกล้อง index={args.camera} ได้")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    show_ids = True
    prev_time = time.perf_counter()
    start_time = prev_time
    last_video_sent = 0.0
    last_ws_sent = 0.0

    print(f"[Tracker] Ready! Player: {player_name} ({player_id}) | UDP -> {args.host}:{args.port}" + (f" | WS -> {ws_url} (Room: {room_code})" if ws_url else ""))

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            now = time.perf_counter()
            detection_result = landmarker.detect_for_video(mp_image, int((now - start_time) * 1000))

            hands_data: List[Dict[str, Any]] = []
            if detection_result.hand_landmarks:
                for i, lm_list in enumerate(detection_result.hand_landmarks):
                    label = detection_result.handedness[i][0].category_name if (detection_result.handedness and i < len(detection_result.handedness)) else "Unknown"
                    hands_data.append({"landmarks": lm_list, "label": label})
                    draw_21_joints(frame, lm_list, show_ids=show_ids)

            gesture_info = classify_gesture(hands_data)

            fps = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now
            target_str = f"WS:{'OK' if (ws_sender and ws_sender.connected) else '...'}" if ws_sender else f"UDP:{args.port}"
            draw_hud(frame, gesture_info, len(hands_data), fps, show_ids, target_str)

            payload = {
                "hand_detected": len(hands_data) > 0,
                "hands_count": len(hands_data),
                "player": player_name,
                "player_id": player_id,
                "room": room_code,
                "action": gesture_info["action"],
                "move_name": gesture_info["move_name"],
                "spell_type": gesture_info["spell_type"],
                "fingers": gesture_info["fingers"],
                "wrist": gesture_info["wrist"],
            }

            sock.sendto(json.dumps(payload).encode("utf-8"), udp_target)

            # ส่งภาพกล้อง (JPEG) เข้า Godot (~15 FPS)
            if (now - last_video_sent) >= 0.066:
                jpg_godot = encode_jpeg_bytes(frame, width=320, height=180, quality=55)
                if jpg_godot and len(jpg_godot) < 60000:
                    sock.sendto(jpg_godot, udp_video_target)
                last_video_sent = now

            # ส่งขึ้น WebSocket (~15 FPS พร้อมภาพกล้องใหญ่ขึ้น 480x270)
            if ws_sender and (now - last_ws_sent) >= 0.066:
                jpg_ws = encode_jpeg_bytes(frame, width=480, height=270, quality=52)
                ws_payload = dict(payload)
                if jpg_ws:
                    ws_payload["frame"] = base64.b64encode(jpg_ws).decode("ascii")
                ws_sender.send(ws_payload)
                last_ws_sent = now

            cv2.imshow("GDG KMUTT - 21-Joint Hand Tracker", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            elif key in (ord("n"), ord("N")):
                show_ids = not show_ids
            # รองรับการกดปุ่ม X ปิดหน้าต่าง OpenCV โดยตรง
            if cv2.getWindowProperty("GDG KMUTT - 21-Joint Hand Tracker", cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        landmarker.close()
        sock.close()
        if ws_sender:
            ws_sender.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="MediaPipe 21-Joint Hand Tracker (UDP + Video + WebSocket)")
    parser.add_argument("--camera", type=int, default=0, help="Camera index")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="UDP host")
    parser.add_argument("--port", type=int, default=5005, help="UDP JSON port")
    parser.add_argument("--video-port", type=int, default=5006, help="UDP JPEG video port")
    parser.add_argument("--ws", type=str, default="", help="WebSocket Relay URL (e.g. ws://localhost:8765)")
    parser.add_argument("--room", type=str, default="", help="Room code for WebSocket mode")
    parser.add_argument("--player", type=str, default="", help="Player name")
    parser.add_argument("--player-id", type=str, default="", help="Unique Player ID")
    parser.add_argument("--model", type=str, default="", help="Path to hand_landmarker.task")
    args = parser.parse_args()
    run_tracker(args)


if __name__ == "__main__":
    main()
