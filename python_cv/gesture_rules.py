"""
gesture_rules.py - MediaPipe 21-Joint Dual-Hand Rules for Spell Arena Duel
==========================================================================
แบ่งหน้าที่ 2 ฝั่งชัดเจน:
- ฝั่งซ้ายจอ (มือซ้าย / x < 0.5)  : บังคับทิศทาง 4 โซน (UP / DOWN / LEFT / RIGHT / CENTER)
- ฝั่งขวาจอ (มือขวา / x >= 0.5) : ออกท่าต่อสู้ 4 ท่า (Attack, Shield, Dodge, Ultimate)

Landmark Index Reference (21 Joints):
  0      : WRIST (ข้อมือ)
  1 - 4  : THUMB (1=CMC, 2=MCP, 3=IP, 4=TIP)
  5 - 8  : INDEX (5=MCP, 6=PIP, 7=DIP, 8=TIP)
  9 - 12 : MIDDLE (9=MCP, 10=PIP, 11=DIP, 12=TIP)
 13 - 16 : RING (13=MCP, 14=PIP, 15=DIP, 16=TIP)
 17 - 20 : PINKY (17=MCP, 18=PIP, 19=DIP, 20=TIP)
"""

import math
from typing import Any, Dict, List


def get_distance(landmarks: List[Any], id_a: int, id_b: int) -> float:
    """คำนวณระยะห่างระหว่าง Landmark 2 จุด (ในพิกัด normalized 0.0 - 1.0)"""
    a = landmarks[id_a]
    b = landmarks[id_b]
    return math.hypot(a.x - b.x, a.y - b.y)


def get_finger_states(landmarks: List[Any]) -> List[int]:
    """
    ตรวจจับสถานะนิ้วทั้ง 5 นิ้ว: [Thumb, Index, Middle, Ring, Pinky]
    คืนค่าเป็น List ของ 0 (งอ) หรือ 1 (กาง)
    """
    states = [0, 0, 0, 0, 0]

    # 1. นิ้วโป้ง (Thumb): เทียบระยะปลายนิ้วโป้ง(4) กับข้อนิ้วโป้ง(3) ไปยังโคนนิ้วก้อย(17)
    dist_thumb_tip = get_distance(landmarks, 4, 17)
    dist_thumb_ip = get_distance(landmarks, 3, 17)
    if dist_thumb_tip > dist_thumb_ip * 1.15:
        states[0] = 1

    # 2-5. นิ้วชี้, กลาง, นาง, ก้อย: เทียบระยะปลายนิ้ว(TIP) กับข้อกลาง(PIP) ไปยังข้อมือ(0)
    finger_pairs = [
        (1, 8, 6),    # Index
        (2, 12, 10),  # Middle
        (3, 16, 14),  # Ring
        (4, 20, 18),  # Pinky
    ]
    for idx, tip_id, pip_id in finger_pairs:
        dist_tip = get_distance(landmarks, tip_id, 0)
        dist_pip = get_distance(landmarks, pip_id, 0)
        if dist_tip > dist_pip * 1.10:
            states[idx] = 1

    return states


def get_hand_tilt_deg(landmarks: List[Any]) -> float:
    """คำนวณมุมเอียงของมือ (องศา) จากข้อมือ(0) ไปยังโคนนิ้วกลาง(9)"""
    dx = landmarks[9].x - landmarks[0].x
    dy = landmarks[9].y - landmarks[0].y
    return math.degrees(math.atan2(dx, -dy))


def get_left_panel_move_zone(
    wrist_x: float,
    wrist_y: float,
    center_x: float = 0.25,
    center_y: float = 0.56,
    deadzone_x: float = 0.055,
    deadzone_y: float = 0.075,
) -> str:
    """
    คำนวณทิศทาง 4 โซน (UP / DOWN / LEFT / RIGHT) + CENTER
    สำหรับฝั่งซ้ายของหน้าจอ (x: 0.00 - 0.50, จุดกึ่งกลางฝั่งซ้ายคือ x=0.25, y=0.56)
    """
    dx = wrist_x - center_x
    dy = wrist_y - center_y
    if abs(dx) < deadzone_x and abs(dy) < deadzone_y:
        return "CENTER"

    # เทียบสัดส่วนระยะห่างแนวแกน X (กว้างครึ่งจอ 0.25) กับแกน Y (สูง 0.36)
    norm_dx = dx / 0.25
    norm_dy = dy / 0.36
    if abs(norm_dx) > abs(norm_dy):
        return "LEFT" if norm_dx < 0 else "RIGHT"
    return "UP" if norm_dy < 0 else "DOWN"


def classify_right_hand_pose(fingers: List[int]) -> Dict[str, str]:
    """
    จำแนกท่ามือขวา — ใช้แค่ 4 ท่าหลักชัดเจน (ไม่มีท่าพนมมือ):
      1. Fist / กำหมัด       -> ATTACK (FIREBALL)
      2. Open Palm / แบมือ    -> SHIELD (SHIELD)
      3. 2 Fingers / ชู 2 นิ้ว -> DODGE (BLINK)
      4. Rock / ท่าร็อก       -> ULTIMATE (METEOR)
    """
    # TODO: น้องๆ สามารถปรับแก้เงื่อนไขทั้ง 4 ท่าตรงนี้ได้ใน Sprint 2!

    # ท่าที่ 1: กำหมัด (0 นิ้ว) -> โจมตี (Attack)
    if fingers == [0, 0, 0, 0, 0]:
        return {
            "action": "ATTACK",
            "move_name": "Fist / กำหมัด",
            "spell_type": "FIREBALL",
        }

    # ท่าที่ 2: แบมือ (4-5 นิ้ว) -> กางโล่ / สะท้อนกระสุน (Shield)
    if fingers == [1, 1, 1, 1, 1] or fingers == [0, 1, 1, 1, 1]:
        return {
            "action": "SHIELD",
            "move_name": "Open Palm / แบมือ",
            "spell_type": "SHIELD",
        }

    # ท่าที่ 3: ชู 2 นิ้ว (ชี้ + กลาง) -> พุ่งหลบอมตะ (Dodge)
    if fingers == [0, 1, 1, 0, 0] or fingers == [1, 1, 1, 0, 0]:
        return {
            "action": "DODGE",
            "move_name": "2 Fingers / ชู 2 นิ้ว",
            "spell_type": "BLINK",
        }

    # ท่าที่ 4: ท่าร็อก (ชี้ + ก้อย) -> ท่าไม้ตาย (Ultimate)
    if fingers == [0, 1, 0, 0, 1] or fingers == [1, 1, 0, 0, 1]:
        return {
            "action": "ULTIMATE",
            "move_name": "Rock / ท่าร็อก",
            "spell_type": "METEOR",
        }

    return {
        "action": "IDLE",
        "move_name": "Ready / พร้อม",
        "spell_type": "NONE",
    }


def classify_gesture(hands_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    แยกประมวลผล 2 ฝั่งหน้าจอ:
    - มือที่อยู่ในฝั่งซ้ายจอ (x < 0.5)  -> คุมทิศทาง (move_dir)
    - มือที่อยู่ในฝั่งขวาจอ (x >= 0.5) -> คุมท่าสกิล 4 ท่า (action)
    """
    if not hands_data:
        return {
            "action": "IDLE",
            "move_name": "No Hand / ไม่พบมือ",
            "spell_type": "NONE",
            "fingers": [0, 0, 0, 0, 0],
            "wrist": {"x": 0.25, "y": 0.56},
            "move_dir": "CENTER",
            "left_detected": False,
            "right_detected": False,
        }

    left_hand_lm = None
    right_hand_lm = None

    # แยกมือตามโซนซ้าย/ขวาบนจอภาพ (หลังจาก flip กระจกแล้ว ซ้ายมือจริงอยู่ x < 0.5, ขวามือจริงอยู่ x >= 0.5)
    for h_info in hands_data:
        lm = h_info["landmarks"]
        # ใช้จุดกลางฝ่ามือ/ข้อมือเฉลี่ย (0 และ 9) เพื่อความนิ่งเวลาขยับใกล้เส้นแบ่งครึ่ง
        anchor_x = (lm[0].x + lm[9].x) * 0.5
        if anchor_x < 0.5:
            if left_hand_lm is None:
                left_hand_lm = lm
        else:
            if right_hand_lm is None:
                right_hand_lm = lm

    # 1. ประมวลผลฝั่งซ้าย (ทิศทาง 4 โซน)
    if left_hand_lm is not None:
        lx = round((left_hand_lm[0].x + left_hand_lm[9].x) * 0.5, 3)
        ly = round((left_hand_lm[0].y + left_hand_lm[9].y) * 0.5, 3)
        move_dir = get_left_panel_move_zone(lx, ly)
        wrist = {"x": lx, "y": ly}
    else:
        move_dir = "CENTER"
        wrist = {"x": 0.25, "y": 0.56}

    # 2. ประมวลผลฝั่งขวา (4 ท่าต่อสู้)
    if right_hand_lm is not None:
        fingers = get_finger_states(right_hand_lm)
        pose = classify_right_hand_pose(fingers)
        action = pose["action"]
        move_name = pose["move_name"]
        spell_type = pose["spell_type"]
    else:
        fingers = [0, 0, 0, 0, 0]
        action = "IDLE"
        move_name = "Wait Right Hand / รอมือขวา"
        spell_type = "NONE"

    return {
        "action": action,
        "move_name": move_name,
        "spell_type": spell_type,
        "fingers": fingers,
        "wrist": wrist,
        "move_dir": move_dir,
        "left_detected": left_hand_lm is not None,
        "right_detected": right_hand_lm is not None,
    }
