"""
gesture_rules.py - MediaPipe 21-Joint Gesture Rules (Workshop File)
====================================================================
ตั้งค่าตัวตนและห้องเล่นตรงนี้ (ไม่ต้องพิมพ์คำสั่งยาวๆ ใน Terminal!):
"""

# =============================================================================
# 1. ตั้งค่าผู้เล่นและห้อง (สำหรับโหมดแข่งออนไลน์ Web Arena)
# =============================================================================
PLAYER_NAME = "Cat"              # ชื่อที่โชว์ในเกม
PLAYER_ID = "CAT01"              # รหัสประจำตัว (เอาไว้เช็กบนหน้าเว็บว่าเป็นกล้องของเรา)
ROOM_CODE = "KMUTT1"             # เลขห้องที่ต้องการเข้า
SERVER_URL = ""                  # เว้น "" = ซ้อมกับบอทในเครื่อง | ออนไลน์ใส่เช่น "ws://localhost:8765"

# =============================================================================
# 2. Pre-written Infrastructure (ฟังก์ชันช่วยคำนวณ — ไม่ต้องแก้ส่วนนี้)
# =============================================================================
import math
from typing import Dict, List, Any


def get_distance(landmarks: List[Any], id_a: int, id_b: int) -> float:
    """คำนวณระยะห่างระหว่าง Landmark 2 จุด (พิกัด 0.0 - 1.0)"""
    a = landmarks[id_a]
    b = landmarks[id_b]
    return math.hypot(a.x - b.x, a.y - b.y)


def get_finger_states(landmarks: List[Any]) -> List[int]:
    """
    ตรวจจับสถานะนิ้วทั้ง 5 นิ้ว: [โป้ง, ชี้, กลาง, นาง, ก้อย]
    คืนค่าเป็น List ของ 0 (งอ) หรือ 1 (กาง)
    """
    states = [0, 0, 0, 0, 0]

    if get_distance(landmarks, 4, 17) > get_distance(landmarks, 3, 17) * 1.15:
        states[0] = 1

    finger_pairs = [
        (1, 8, 6),   # Index
        (2, 12, 10), # Middle
        (3, 16, 14), # Ring
        (4, 20, 18), # Pinky
    ]
    for idx, tip_id, pip_id in finger_pairs:
        if get_distance(landmarks, tip_id, 0) > get_distance(landmarks, pip_id, 0) * 1.10:
            states[idx] = 1

    return states


# =============================================================================
# 3. Hands-on Challenge (#TODO): ออกแบบเงื่อนไขท่ามือของตัวเอง!
# =============================================================================
def classify_gesture(hands_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    แปลงข้อมูล 21 Joints เป็น 4 ท่าหลัก: Attack, เกราะ, Dodge, Ultimate
    """
    if not hands_data:
        return {
            "action": "IDLE",
            "move_name": "รอท่ามือ...",
            "spell_type": "NONE",
            "fingers": [0, 0, 0, 0, 0],
            "wrist": {"x": 0.5, "y": 0.5},
        }

    primary = hands_data[0]
    lm = primary["landmarks"]
    fingers = get_finger_states(lm)
    wrist = {"x": round(lm[0].x, 3), "y": round(lm[0].y, 3)}

    # -------------------------------------------------------------------------
    # #TODO Challenge: ท่า Ultimate (น้องๆ ออกแบบท่าแปลกๆ ฮาๆ ตรงนี้ได้เลย!)
    # -------------------------------------------------------------------------
    # ตัวอย่าง: ประกบ 2 มือ (พนมมือ) -> Ultimate
    if len(hands_data) >= 2:
        lm2 = hands_data[1]["landmarks"]
        wrist_dist = math.hypot(lm[0].x - lm2[0].x, lm[0].y - lm2[0].y)
        index_dist = math.hypot(lm[8].x - lm2[8].x, lm[8].y - lm2[8].y)
        if wrist_dist < 0.18 and index_dist < 0.18:
            return {
                "action": "ULTIMATE",
                "move_name": "Ultimate",
                "spell_type": "METEOR",
                "fingers": fingers,
                "wrist": wrist,
            }

    # ตัวอย่าง: ท่าร็อก (ชูนิ้วชี้+ก้อย), กดไลก์ (ชูนิ้วโป้ง), หรือจีบนิ้ว (โป้งชี้แตะกัน)
    pinch_dist = get_distance(lm, 4, 8)
    is_rock = fingers in ([0, 1, 0, 0, 1], [1, 1, 0, 0, 1])
    is_thumbs_up = fingers == [1, 0, 0, 0, 0]
    is_pinch = pinch_dist < 0.045 and fingers[2] == 0 and fingers[3] == 0 and fingers[4] == 0
    if is_rock or is_thumbs_up or is_pinch:
        return {
            "action": "ULTIMATE",
            "move_name": "Ultimate",
            "spell_type": "METEOR",
            "fingers": fingers,
            "wrist": wrist,
        }

    # -------------------------------------------------------------------------
    # ท่าพื้นฐาน 3 ท่า: Attack / เกราะ / Dodge
    # -------------------------------------------------------------------------
    if fingers == [0, 0, 0, 0, 0]:
        return {
            "action": "ATTACK",
            "move_name": "Attack",
            "spell_type": "FIREBALL",
            "fingers": fingers,
            "wrist": wrist,
        }

    if fingers in ([1, 1, 1, 1, 1], [0, 1, 1, 1, 1]):
        return {
            "action": "SHIELD",
            "move_name": "เกราะ",
            "spell_type": "SHIELD",
            "fingers": fingers,
            "wrist": wrist,
        }

    if fingers == [0, 1, 1, 0, 0]:
        return {
            "action": "DODGE",
            "move_name": "Dodge",
            "spell_type": "BLINK",
            "fingers": fingers,
            "wrist": wrist,
        }

    return {
        "action": "IDLE",
        "move_name": "พร้อม...",
        "spell_type": "NONE",
        "fingers": fingers,
        "wrist": wrist,
    }
