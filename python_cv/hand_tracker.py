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
import json
import os
import socket
import time
from pathlib import Path
from typing import List, Dict, Any

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from gesture_rules import classify_gesture

# สี (BGR) แยกตามกลุ่มข้อต่อของแต่ละนิ้ว
JOINT_COLORS = {
    0: (255, 255, 255),  # Wrist - White
    1: (0, 200, 255), 2: (0, 200, 255), 3: (0, 200, 255), 4: (0, 200, 255),      # Thumb - Yellow/Gold
    5: (0, 255, 120), 6: (0, 255, 120), 7: (0, 255, 120), 8: (0, 255, 120),      # Index - Green
    9: (255, 200, 0), 10: (255, 200, 0), 11: (255, 200, 0), 12: (255, 200, 0),   # Middle - Cyan
    13: (255, 100, 200), 14: (255, 100, 200), 15: (255, 100, 200), 16: (255, 100, 200), # Ring - Pink
    17: (120, 120, 255), 18: (120, 120, 255), 19: (120, 120, 255), 20: (120, 120, 255), # Pinky - Coral
}

ACTION_COLORS = {
    "IDLE": (180, 180, 180),
    "ATTACK": (0, 100, 255),
    "SHIELD": (255, 200, 0),
    "DODGE": (255, 120, 255),
    "ULTIMATE": (0, 255, 255),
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


def draw_hud(frame, result: Dict[str, Any], hands_count: int, fps: float, show_ids: bool, target_str: str) -> None:
    """วาดแถบข้อมูล Gesture และสถานะนิ้วบนหน้าจอ"""
    h, w, _ = frame.shape
    action = result["action"]
    move_name = result["move_name"]
    fingers = result["fingers"]
    color = ACTION_COLORS.get(action, (255, 255, 255))

    # พื้นหลังโปร่งแสงด้านบน
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 105), (15, 18, 28), -1)
    cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

    cv2.putText(
        frame,
        f"ACTION: {action}  |  {move_name}",
        (16, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.78,
        color,
        2,
        cv2.LINE_AA,
    )

    finger_names = ["T", "I", "M", "R", "P"]
    for i, (fname, state) in enumerate(zip(finger_names, fingers)):
        bx = 18 + i * 52
        by = 52
        fill = (0, 220, 120) if state == 1 else (60, 60, 75)
        cv2.rectangle(frame, (bx, by), (bx + 42, by + 34), fill, -1)
        cv2.rectangle(frame, (bx, by), (bx + 42, by + 34), (220, 220, 220), 1)
        cv2.putText(
            frame,
            f"{fname}:{state}",
            (bx + 5, by + 23),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (15, 15, 15) if state == 1 else (200, 200, 200),
            1,
            cv2.LINE_AA,
        )

    cv2.putText(
        frame,
        f"Hands: {hands_count} | FPS: {fps:.0f} | Target: {target_str}",
        (295, 76),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (200, 210, 230),
        1,
        cv2.LINE_AA,
    )

    cv2.putText(
        frame,
        f"[N] Joint IDs: {'ON' if show_ids else 'OFF'}   [Q/ESC] Quit",
        (16, h - 14),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (210, 210, 210),
        1,
        cv2.LINE_AA,
    )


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

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"ไม่สามารถเปิดกล้อง index={args.camera} ได้")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    show_ids = True
    prev_time = time.perf_counter()
    start_time = prev_time

    print(f"[Tracker] Started! Sending UDP JSON to {args.host}:{args.port}")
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
            }

            sock.sendto(json.dumps(payload).encode("utf-8"), udp_target)

            fps = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now
            draw_hud(
                frame,
                gesture_info,
                len(hands_data),
                fps,
                show_ids,
                f"UDP {args.host}:{args.port}",
            )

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


def main() -> None:
    parser = argparse.ArgumentParser(description="MediaPipe 21-Joint Hand Tracker (UDP)")
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="UDP host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5005, help="UDP port (default: 5005)")
    parser.add_argument("--player", type=str, default="Player1", help="Player display name")
    parser.add_argument("--room", type=str, default="LOCAL", help="Room code (for Cloud mode)")
    parser.add_argument("--model", type=str, default="", help="Path to hand_landmarker.task")
    args = parser.parse_args()
    run_tracker(args)


if __name__ == "__main__":
    main()
