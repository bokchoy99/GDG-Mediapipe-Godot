"""
gesture_rules.py - MediaPipe 21-Joint Gesture Rules for Spell Arena Duel
=======================================================================
Workshop Starter & Reference File:
- ใช้ข้อมูล 21 Hand Landmarks (จุดที่ 0 ถึง 20) จาก MediaPipe HandLandmarker
- น้องๆ สามารถแก้ไข/เพิ่มท่าแปลกๆ ฮาๆ ในฟังก์ชัน `classify_gesture()` ได้เลย!

Landmark Index Reference (21 Joints):
  0      : WRIST (ข้อมือ)
  1 - 4  : THUMB (1=CMC, 2=MCP, 3=IP, 4=TIP)
  5 - 8  : INDEX (5=MCP, 6=PIP, 7=DIP, 8=TIP)
  9 - 12 : MIDDLE (9=MCP, 10=PIP, 11=DIP, 12=TIP)
 13 - 16 : RING (13=MCP, 14=PIP, 15=DIP, 16=TIP)
 17 - 20 : PINKY (17=MCP, 18=PIP, 19=DIP, 20=TIP)
"""

import math
from typing import Dict, List, Any


def get_distance(landmarks: List[Any], id_a: int, id_b: int) -> float:
    """คำนวณระยะห่างระหว่าง Landmark 2 จุด (ในพิกัด normalized 0.0 - 1.0)"""
    a = landmarks[id_a]
    b = landmarks[id_b]
    return math.hypot(a.x - b.x, a.y - b.y)


def get_finger_states(landmarks: List[Any]) -> List[int]:
    """
    ตรวจจับสถานะนิ้วทั้ง 5 นิ้ว: [Thumb, Index, Middle, Ring, Pinky]
    คืนค่าเป็น List ของ 0 (งอ) หรือ 1 (กาง)
    ใช้วิธีเทียบระยะห่างกับข้อมือ/โคนนิ้วก้อย ทำให้แม่นยำแม้เอียงมือ
    """
    states = [0, 0, 0, 0, 0]

    # 1. นิ้วโป้ง (Thumb): เทียบระยะปลายนิ้วโป้ง(4) กับข้อนิ้วโป้ง(3) ไปยังโคนนิ้วก้อย(17)
    dist_thumb_tip = get_distance(landmarks, 4, 17)
    dist_thumb_ip = get_distance(landmarks, 3, 17)
    if dist_thumb_tip > dist_thumb_ip * 1.15:
        states[0] = 1

    # 2-5. นิ้วชี้, กลาง, นาง, ก้อย: เทียบระยะปลายนิ้ว(TIP) กับข้อกลาง(PIP) ไปยังข้อมือ(0)
    finger_pairs = [
        (1, 8, 6),   # Index
        (2, 12, 10), # Middle
        (3, 16, 14), # Ring
        (4, 20, 18), # Pinky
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
    # 0 องศา = ชี้ขึ้นตรง, ลบ = เอียงซ้าย, บวก = เอียงขวา
    return math.degrees(math.atan2(dx, -dy))


def classify_gesture(hands_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    แปลงข้อมูลมือ (21 Joints) เป็น Action ของเกม Spell Arena Duel

    Parameters:
        hands_data: List ของ dict ที่แต่ละตัวมี:
            - "landmarks": list 21 จุด (มี .x, .y, .z)
            - "label": "Left" หรือ "Right"

    Returns:
        dict สำหรับส่งเข้า Godot / Web Arena:
            - "action": "IDLE" | "ATTACK" | "SHIELD" | "DODGE" | "ULTIMATE"
            - "move_name": ชื่อท่าที่โชว์บนหน้าจอ (ตั้งชื่อฮาๆ ได้เลย!)
            - "spell_type": "NONE" | "FIREBALL" | "SHIELD" | "BLINK" | "METEOR" | "DRAIN" | "RAPID" | "CHAOS"
            - "fingers": [Thumb, Index, Middle, Ring, Pinky]
            - "wrist": {"x": float, "y": float}
    """
    if not hands_data:
        return {
            "action": "IDLE",
            "move_name": "Waiting for Hand...",
            "spell_type": "NONE",
            "fingers": [0, 0, 0, 0, 0],
            "wrist": {"x": 0.5, "y": 0.5},
        }

    # ใช้มือหลัก (มือแรกที่ตรวจเจอ)
    primary = hands_data[0]
    lm = primary["landmarks"]
    fingers = get_finger_states(lm)
    wrist = {"x": round(lm[0].x, 3), "y": round(lm[0].y, 3)}

    # -------------------------------------------------------------------------
    # [ส่วนพิเศษ 2 มือ] ท่าประกบมือ / พนมมือ (Two-Hand Prayer Ultimate!)
    # -------------------------------------------------------------------------
    if len(hands_data) >= 2:
        lm2 = hands_data[1]["landmarks"]
        wrist_dist = math.hypot(lm[0].x - lm2[0].x, lm[0].y - lm2[0].y)
        index_dist = math.hypot(lm[8].x - lm2[8].x, lm[8].y - lm2[8].y)
        if wrist_dist < 0.18 and index_dist < 0.18:
            return {
                "action": "ULTIMATE",
                "move_name": "Pray for Grade A!!",
                "spell_type": "CHAOS",
                "fingers": fingers,
                "wrist": wrist,
            }

    # -------------------------------------------------------------------------
    # TODO: CUSTOM ULTIMATE GESTURES (น้องๆ ออกแบบท่าแปลกๆ ฮาๆ ตรงนี้ได้เลย!)
    # -------------------------------------------------------------------------
    # ตัวอย่าง 1: ท่าร็อก / คาราบาว (ชูนิ้วชี้ + นิ้วก้อย)
    if fingers == [0, 1, 0, 0, 1] or fingers == [1, 1, 0, 0, 1]:
        return {
            "action": "ULTIMATE",
            "move_name": "Rock 'n' Roll Meteor!",
            "spell_type": "METEOR",
            "fingers": fingers,
            "wrist": wrist,
        }

    # ตัวอย่าง 2: ท่ามินิฮาร์ท / จีบนิ้ว (ปลายนิ้วโป้ง 4 ใกล้ปลายนิ้วชี้ 8)
    pinch_dist = get_distance(lm, 4, 8)
    if pinch_dist < 0.045 and fingers[2] == 0 and fingers[3] == 0 and fingers[4] == 0:
        return {
            "action": "ULTIMATE",
            "move_name": "Mini-Heart Barrage!",
            "spell_type": "RAPID",
            "fingers": fingers,
            "wrist": wrist,
        }

    # ตัวอย่าง 3: ท่ากดไลก์ (ชูแค่นิ้วโป้ง)
    if fingers == [1, 0, 0, 0, 0]:
        return {
            "action": "ULTIMATE",
            "move_name": "Like & Subscribe Drain!",
            "spell_type": "DRAIN",
            "fingers": fingers,
            "wrist": wrist,
        }

    # -------------------------------------------------------------------------
    # ท่าพื้นฐานของเกม (Standard Combat Moves)
    # -------------------------------------------------------------------------
    # 1. กำหมัด (0 นิ้ว) -> โจมตี (Attack)
    if fingers == [0, 0, 0, 0, 0]:
        return {
            "action": "ATTACK",
            "move_name": "Power Blast!",
            "spell_type": "FIREBALL",
            "fingers": fingers,
            "wrist": wrist,
        }

    # 2. แบมือ 5 นิ้ว (หรือ 4 นิ้วไม่รวมโป้ง) -> กางโล่ (Shield)
    if fingers == [1, 1, 1, 1, 1] or fingers == [0, 1, 1, 1, 1]:
        return {
            "action": "SHIELD",
            "move_name": "Aegis Barrier!",
            "spell_type": "SHIELD",
            "fingers": fingers,
            "wrist": wrist,
        }

    # 3. ชู 2 นิ้ว (Peace Sign) -> หลบฉาก (Dodge / Blink)
    if fingers == [0, 1, 1, 0, 0]:
        return {
            "action": "DODGE",
            "move_name": "Shadow Blink!",
            "spell_type": "BLINK",
            "fingers": fingers,
            "wrist": wrist,
        }

    # ค่าเริ่มต้น (ไม่ตรงท่าไหนเลย)
    return {
        "action": "IDLE",
        "move_name": "Ready...",
        "spell_type": "NONE",
        "fingers": fingers,
        "wrist": wrist,
    }
