# Play with Vision: Spell Arena Duel (MediaPipe + Godot 4.7)

> **GDG on Campus KMUTT — Hands-on Workshop**  
> สร้างเกมต่อสู้เวทมนตร์ 2D ที่ควบคุมด้วยท่ามือผ่านกล้อง Webcam แบบ Real-time ด้วย **Google MediaPipe Hands (21 Landmarks)** + **Godot Engine 4.7** โดยไม่ต้องเทรนโมเดล AI เอง

---

## System Architecture

```mermaid
flowchart LR
    Cam["Webcam"] --> Py["Python + MediaPipe\n(21 Hand Landmarks)"]
    Py -- "UDP :5005 (JSON Gesture)" --> Godot["Godot 4.7 Engine\n(Spell Arena Duel)"]
    Py -- "UDP :5006 (Live Camera JPEG)" --> Godot
    Py -. "WebSocket /ws (Optional)" .-> Cloud["Cloud Arena Server\n(Docker / Cloud Run :8080)"]
```

---

## Dual-Hand Controls (แบ่งครึ่งจอ ซ้ายเดิน / ขวาร่ายเวท)

| โซนหน้าจอกล้อง | ท่าทาง / ตำแหน่งมือ | Action ในเกม | Keyboard Fallback |
| :--- | :--- | :--- | :--- |
| **ฝั่งซ้าย (`x < 0.5`)** | ขยับมือ 4 ทิศ (`UP` / `DOWN` / `LEFT` / `RIGHT` / `CENTER`) | บังคับทิศทางตัวละคร | `W` `A` `S` `D` / ลูกศร |
| **ฝั่งขวา (`x >= 0.5`)** | **กำหมัด** (`[0,0,0,0,0]`) | `ATTACK` — ยิงลูกไฟ **Fireball** | `J` |
| **ฝั่งขวา (`x >= 0.5`)** | **แบมือ 4–5 นิ้ว** (`[1,1,1,1,1]`) | `SHIELD` — กางโล่สะท้อนกระสุน | `K` |
| **ฝั่งขวา (`x >= 0.5`)** | **ชู 2 นิ้ว** (`[0,1,1,0,0]`) | `DODGE` — พุ่งหลบอมตะ **Blink** | `L` |
| **ฝั่งขวา (`x >= 0.5`)** | **ท่าร็อก** (`[0,1,0,0,1]`) | `ULTIMATE` — ท่าไม้ตาย **Meteor** | `U` |

> น้องๆ สามารถออกแบบหรือปรับแต่งเงื่อนไขท่ามือของตัวเองได้ที่ไฟล์ `python_cv/gesture_rules.py`

---

## Project Structure

```text
GDG-Mediapipe-Godot/
├── python_cv/
│   ├── hand_tracker.py          # เปิดกล้อง + วาด 21 ข้อต่อ + ส่ง UDP (5005/5006) & WebSocket
│   ├── gesture_rules.py         # Logic แปลงพิกัด 21 ข้อต่อเป็นทิศทาง & ท่าร่ายเวท 4 ท่า
│   ├── cloud_arena_server.py    # Live Web Dashboard + WebSocket Relay (:8080)
│   └── models/
│       └── hand_landmarker.task # โมเดล MediaPipe Hand Landmarker พร้อมใช้งาน
├── Godot/
│   └── SpellArenaDuel/          # โปรเจกต์เกม Godot 4.7 (1600x900 Arena + Live Camera HUD)
│       ├── project.godot
│       ├── scenes/Main.tscn
│       └── scripts/             # main.gd, player.gd, boss.gd, projectile.gd, udp_receiver.gd
├── cloud_arena/                 # Container สำหรับ Deploy Cloud Arena ขึ้น Cloud Run / Docker
│   ├── Dockerfile
│   ├── requirements.txt
│   └── server.py
├── docker-compose.yml
└── requirements.txt
```

---

## Quick Start

### 1. ติดตั้ง Python Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. โหมดเล่นกับ Boss บนเครื่อง (MediaPipe + Godot 4.7)
1. **รันตัวจับท่ามือ Python:**
   ```powershell
   python python_cv/hand_tracker.py
   ```
   *(กด `N` เพื่อเปิด/ปิดตัวเลขข้อต่อ `0-20`, กด `Q` หรือ `ESC` เพื่อปิดกล้อง)*
2. **เปิดเกมใน Godot Engine 4.7:**
   - Import โปรเจกต์จากไฟล์ `Godot/SpellArenaDuel/project.godot`
   - กด **Run Project (`F5`)** แล้วกดปุ่ม **Start** บนหน้าจอเกมได้เลย

### 3. โหมด Cloud Arena Dashboard (Optional Multiplayer / Live Room)
```powershell
# รันผ่าน Python โดยตรง
python cloud_arena/server.py --port 8080

# หรือรันผ่าน Docker Compose
docker compose up --build -d
```
เปิดเบราว์เซอร์ที่ `http://localhost:8080` แล้วเชื่อมกล้องเข้าห้องด้วยคำสั่ง:
```powershell
python python_cv/hand_tracker.py --ws ws://localhost:8080/ws --room KMUTT1 --player Player1
```

---

## Workshop Flow (5 Hours · 5 Sprints)

| Sprint | หัวข้อ | กิจกรรมหลัก |
| :---: | :--- | :--- |
| **Sprint 1** | **Icebreaking & Showcase** | เล่นเกมตัวอย่างด้วยกล้องจริง + ทำความเข้าใจภาพรวม Input Pipeline |
| **Sprint 2** | **MediaPipe Vision Lab** | รู้จัก 21 Hand Landmarks และเขียน `if-else` แปลงท่ามือใน `gesture_rules.py` |
| **Sprint 3** | **Godot Intro & Nodes** | รู้จัก Scene, Nodes (`CharacterBody2D`, `Timer`, `HUD`) และทดสอบเกมด้วยคีย์บอร์ด *(พักเบรกใหญ่หลังจบ Sprint 3)* |
| **Sprint 4** | **Godot Logic + MediaPipe Bridge** | เชื่อมสัญญาณ UDP (`5005` JSON + `5006` Camera) เข้ากับ Action และ Edge Trigger ของตัวละคร |
| **Sprint 5** | **Playtest & Arena Battle** | ปรับจูนท่าไม้ตายของตัวเอง ทดสอบจริง และประลองกับเพื่อนในห้อง |
