"""
gesture_rules.py - MediaPipe 21-Joint Gesture Rules for Spell Arena Duel
=======================================================================
มี 4 ท่าหลักสำหรับเกม:
  1. Attack   (กำหมัด)
  2. เกราะ     (แบมือ 5 นิ้ว)
  3. Dodge    (ชู 2 นิ้ว)
  4. Ultimate (ท่าพิเศษ — น้องๆ ออกแบบท่าแปลกๆ เองในส่วน # TODO ได้เลย!)

Landmark Index Reference (21 Joints):
  0      : WRIST (ข้อมือ)
  1 - 4  : THUMB (4 = ปลายนิ้วโป้ง)
  5 - 8  : INDEX (8 = ปลายนิ้วชี้)
  9 - 12 : MIDDLE (12 = ปลายนิ้วกลาง)
 13 - 16 : RING (16 = ปลายนิ้วนาง)
 17 - 20 : PINKY (20 = ปลายนิ้วก้อย)
"""

import math
from typing import Dict, List, Any


def get_distance(landmarks: List[Any], id_a: int, id_b: int) -> float:
    """คำนวณระยะห่างระหว่าง Landmark 2 จุด (พิกัด 0.0 - 1.0)"""
    a = landmarks[id_a]
    b = landmarks[id_b]
    return math.hypot(a.x - b.x, a.y - b.y)


def get_finger_states(landmarks: List[Any]) -> List[int]:
    """
    ตรวจจับสถานะนิ้วทั้ง 5 นิ้ว: [Thumb, Index, Middle, Ring, Pinky]
    คืนค่าเป็น List ของ 0 (งอ) หรือ 1 (กาง)
    """
    states = [0, 0, 0, 0, 0]

    # นิ้วโป้ง: เทียบระยะปลายนิ้วโป้ง(4) กับข้อ(3) ไปยังโคนนิ้วก้อย(17)
    if get_distance(landmarks, 4, 17) > get_distance(landmarks, 3, 17) * 1.15:
        states[0] = 1

    # นิ้วชี้, กลาง, นาง, ก้อย: เทียบระยะปลายนิ้ว(TIP) กับข้อกลาง(PIP) ไปยังข้อมือ(0)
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
    # TODO: ท่า Ultimate (น้องๆ ออกแบบท่าแปลกๆ ฮาๆ ตรงนี้ได้เลย!)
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

    # ตัวอย่าง: ท่าร็อก (ชูนิ้วชี้+ก้อย), กดไลก์ (ชูนิ้วโป้ง), หรือจีบนิ้ว (โป้งชี้แตะกัน) -> Ultimate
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
    # 1. กำหมัด -> Attack
    if fingers == [0, 0, 0, 0, 0]:
        return {
            "action": "ATTACK",
            "move_name": "Attack",
            "spell_type": "FIREBALL",
            "fingers": fingers,
            "wrist": wrist,
        }

    # 2. แบมือ 4-5 นิ้ว -> เกราะ (Shield)
    if fingers in ([1, 1, 1, 1, 1], [0, 1, 1, 1, 1]):
        return {
            "action": "SHIELD",
            "move_name": "เกราะ",
            "spell_type": "SHIELD",
            "fingers": fingers,
            "wrist": wrist,
        }

    # 3. ชู 2 นิ้ว -> Dodge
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
