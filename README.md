# GDG KMUTT - Spell Arena Duel (MediaPipe 21-Joint + Godot 4.7.2 + Web Arena)

โปรเจกต์ Workshop: **Play with Vision: Hands-on Gesture Game Development with MediaPipe & Godot**

## 4 ท่าหลักในเกม
1. **Attack** — กำหมัด
2. **เกราะ** — แบมือ 4–5 นิ้ว
3. **Dodge** — ชู 2 นิ้ว
4. **Ultimate** — ท่าร็อก 🤘 / กดไลก์ 👍 / จีบนิ้ว 🤏 / พนมมือ 2 ข้าง 🙏 *(น้องๆ ออกแบบท่าเองได้ใน `python_cv/gesture_rules.py`)*

---

## วิธีติดตั้ง
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## โหมด 1: ซ้อมเดี่ยวกับบอท (Python + Godot 4.7.2)
1. เปิดกล้อง 21-Joint:
   ```powershell
   python .\python_cv\hand_tracker.py
   ```
2. เปิดเกม Godot:
   - เปิดโปรเจกต์โฟลเดอร์ `godot_game/` ด้วย **Godot 4.7.2** แล้วกด Run (F5)
   - คีย์บอร์ดทดสอบ: `J` = Attack, `K` = เกราะ, `L` = Dodge, `Space` = Ultimate, `R` = เล่นใหม่

## โหมด 2: แข่ง 1v1 บนเว็บ / Cloud (WebSocket Relay + Web Arena)
1. เปิดเซิร์ฟเวอร์กลาง (HTTP `:8080` + WebSocket `:8765`):
   ```powershell
   python .\web_arena\relay_server.py
   ```
2. เปิดหน้าเว็บเกม: [http://localhost:8080](http://localhost:8080) แล้วกด **เชื่อมต่อห้อง** (รหัสห้อง `KMUTT1`)
3. ผู้เล่น 1 และ 2 รัน `hand_tracker.py` จากเครื่องตัวเองเข้าห้องเดียวกัน:
   ```powershell
   python .\python_cv\hand_tracker.py --ws ws://localhost:8765 --room KMUTT1 --player Cat
   python .\python_cv\hand_tracker.py --ws ws://localhost:8765 --room KMUTT1 --player Da
   ```
