# GDG KMUTT - Spell Arena Duel (MediaPipe 21-Joint + Godot 4.7.2)

โปรเจกต์ Workshop: **Play with Vision: Hands-on Gesture Game Development with MediaPipe & Godot**

## Batch 1: Python 21-Joint Hand Tracker
- `python_cv/hand_tracker.py` — ตรวจจับมือ 21 ข้อต่อด้วย MediaPipe `HandLandmarker` (`1.2.3`) และส่ง JSON ผ่าน UDP (`127.0.0.1:5005`)
- `python_cv/gesture_rules.py` — กฎ `if-else` แปลงท่ามือเป็น Action & Custom Ultimate (แก้ไข/เพิ่มท่าแปลกๆ ได้ตรงนี้)
- `python_cv/models/hand_landmarker.task` — โมเดล MediaPipe Hands แบบ Offline

### วิธีติดตั้งและรันทดสอบ
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python .\python_cv\hand_tracker.py
```
- กด `N` เพื่อเปิด/ปิดเลขข้อต่อ `0-20`
- กด `Q` หรือ `ESC` เพื่อปิดหน้าต่าง
