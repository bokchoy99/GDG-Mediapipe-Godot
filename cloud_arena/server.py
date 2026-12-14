"""
cloud_arena_server.py - Google Cloud Run Ready Web Dashboard + WebSocket Relay
==============================================================================
รองรับทั้งหน้าเว็บ Live Dashboard (HTTP GET /) และ WebSocket (/ หรือ /ws) บน Port เดียวกัน (ค่าเริ่มต้น 8080)
พร้อมใช้งานทั้งแบบ Local และ Deploy ขึ้น Google Cloud Run ทันที!

วิธีรันในเครื่อง (Local):
    python python_cv/cloud_arena_server.py --port 8080
    เปิดเบราว์เซอร์ที่: http://localhost:8080
    ต่อกล้องเข้า Cloud: python python_cv/hand_tracker.py --ws ws://localhost:8080/ws --room ROOM1 --player Cat
"""

import argparse
import asyncio
from collections import defaultdict
from http import HTTPStatus
import json
import os
import time
from typing import Any, Dict, Set

import websockets
from websockets.asyncio.server import ServerConnection
from websockets.http11 import Request, Response

ROOMS: Dict[str, Set[ServerConnection]] = defaultdict(set)
LATEST_PLAYERS: Dict[str, Dict[str, Any]] = {}

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Spell Arena Cloud — GDG KMUTT</title>
  <style>
    :root {
      --bg: #F0F7FF;
      --card: #FFFFFF;
      --border: #AECBFA;
      --blue: #1A73E8;
      --blue-soft: #E8F0FE;
      --red: #EA4335;
      --yellow: #FBBC04;
      --green: #34A853;
      --text: #202124;
      --muted: #5F6368;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; }
    .google-strip { display: flex; height: 5px; width: 100%; }
    .google-strip div { flex: 1; }
    header {
      background: var(--card);
      border-bottom: 2px solid var(--border);
      padding: 16px 28px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
    }
    .title-group h1 { font-size: 22px; color: var(--blue); }
    .title-group p { font-size: 13px; color: var(--muted); }
    .controls { display: flex; align-items: center; gap: 10px; }
    input {
      padding: 8px 12px;
      border: 1.5px solid var(--border);
      border-radius: 8px;
      background: var(--blue-soft);
      color: var(--text);
      font-weight: 600;
      width: 130px;
    }
    button {
      padding: 8px 16px;
      border: none;
      border-radius: 8px;
      background: var(--blue);
      color: white;
      font-weight: 600;
      cursor: pointer;
    }
    button:hover { opacity: 0.92; }
    .badge {
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      background: var(--blue-soft);
      color: var(--blue);
    }
    .badge.ok { background: #E6F4EA; color: #1E8E3E; }
    main { max-width: 1200px; margin: 24px auto; padding: 0 20px; display: grid; gap: 20px; }
    .cmd-box {
      background: var(--card);
      border: 2px solid var(--border);
      border-radius: 14px;
      padding: 16px 20px;
    }
    .cmd-box h3 { font-size: 15px; color: var(--blue); margin-bottom: 8px; }
    code {
      display: block;
      background: var(--blue-soft);
      padding: 10px 14px;
      border-radius: 8px;
      font-family: Consolas, monospace;
      font-size: 13px;
      color: #174EA6;
      word-break: break-all;
    }
    .players-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 18px;
    }
    .player-card {
      background: var(--card);
      border: 2px solid var(--border);
      border-radius: 16px;
      padding: 20px;
      box-shadow: 0 4px 14px rgba(26, 115, 232, 0.06);
    }
    .player-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .player-name { font-size: 18px; font-weight: 700; color: var(--text); }
    .pose-banner {
      background: var(--blue-soft);
      border-radius: 10px;
      padding: 12px 14px;
      margin-bottom: 14px;
      font-size: 18px;
      font-weight: 700;
      color: var(--blue);
      text-align: center;
    }
    .fingers-row { display: flex; gap: 8px; justify-content: center; margin-bottom: 14px; }
    .finger-pill {
      padding: 6px 12px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 700;
      background: var(--blue-soft);
      color: var(--muted);
      border: 1px solid var(--border);
    }
    .finger-pill.on { background: var(--blue); color: white; border-color: var(--blue); }
    .zone-pad {
      display: grid;
      grid-template-columns: repeat(3, 64px);
      grid-template-rows: repeat(3, 36px);
      gap: 6px;
      justify-content: center;
    }
    .zcell {
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 8px;
      font-size: 11px;
      font-weight: 700;
      background: #F4F8FE;
      border: 1px solid var(--border);
      color: var(--muted);
    }
    .zcell.active { background: var(--blue); color: white; border-color: var(--blue); }
    .empty-state {
      background: var(--card);
      border: 2px dashed var(--border);
      border-radius: 16px;
      padding: 44px 20px;
      text-align: center;
      color: var(--muted);
    }
  </style>
</head>
<body>
  <div class="google-strip">
    <div style="background:#4285F4"></div>
    <div style="background:#EA4335"></div>
    <div style="background:#FBBC04"></div>
    <div style="background:#34A853"></div>
  </div>
  <header>
    <div class="title-group">
      <h1>Spell Arena Cloud Dashboard</h1>
      <p>GDG KMUTT — Live MediaPipe Gesture &amp; 4-Zone Monitor (Google Cloud Ready)</p>
    </div>
    <div class="controls">
      <label for="roomInput" style="font-size:13px;color:var(--muted);font-weight:600;">Room:</label>
      <input id="roomInput" value="ROOM1" />
      <button onclick="switchRoom()">Join Room</button>
      <span id="wsBadge" class="badge">Connecting...</span>
    </div>
  </header>

  <main>
    <div class="cmd-box">
      <h3>คำสั่งเชื่อมต่อกล้อง MediaPipe เข้าห้องนี้ (Copy ไปรันใน PowerShell):</h3>
      <code id="cmdText"></code>
    </div>

    <div id="playersContainer" class="players-grid">
      <div class="empty-state">
        ยังไม่มีผู้เล่นส่งสัญญาณเข้ามาในห้องนี้ — รันคำสั่งด้านบนเพื่อเริ่มส่งท่าจากกล้อง MediaPipe ได้เลย!
      </div>
    </div>
  </main>

  <script>
    let ws = null;
    let currentRoom = "ROOM1";
    const players = {};

    function getWsUrl() {
      const proto = location.protocol === "https:" ? "wss:" : "ws:";
      return `${proto}//${location.host}/ws`;
    }

    function updateCmdBox() {
      const wsUrl = getWsUrl();
      document.getElementById("cmdText").textContent =
        `.\\.venv\\Scripts\\python.exe .\\python_cv\\hand_tracker.py --ws ${wsUrl} --room ${currentRoom} --player Cat`;
    }

    function connectWs() {
      if (ws) { try { ws.close(); } catch(e) {} }
      updateCmdBox();
      const badge = document.getElementById("wsBadge");
      badge.textContent = "Connecting...";
      badge.className = "badge";

      ws = new WebSocket(getWsUrl());
      ws.onopen = () => {
        badge.textContent = `WS Connected (${currentRoom})`;
        badge.className = "badge ok";
        ws.send(JSON.stringify({ type: "spectate", room: currentRoom }));
      };
      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.player) {
            players[data.player] = { ...data, seenAt: Date.now() };
            renderPlayers();
          }
        } catch (e) {}
      };
      ws.onclose = () => {
        badge.textContent = "Reconnecting...";
        badge.className = "badge";
        setTimeout(connectWs, 2000);
      };
    }

    function switchRoom() {
      currentRoom = document.getElementById("roomInput").value.trim() || "LOCAL";
      for (const k of Object.keys(players)) delete players[k];
      renderPlayers();
      updateCmdBox();
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "spectate", room: currentRoom }));
        document.getElementById("wsBadge").textContent = `WS Connected (${currentRoom})`;
      }
    }

    function renderPlayers() {
      const container = document.getElementById("playersContainer");
      const entries = Object.values(players).filter(p => (Date.now() - p.seenAt) < 15000);
      if (entries.length === 0) {
        container.innerHTML = `<div class="empty-state">ยังไม่มีผู้เล่นส่งสัญญาณเข้ามาในห้อง <b>${currentRoom}</b></div>`;
        return;
      }
      const fNames = ["T", "I", "M", "R", "P"];
      container.innerHTML = entries.map(p => {
        const fingers = p.fingers || [0,0,0,0,0];
        const dir = p.move_dir || "CENTER";
        const pills = fNames.map((fn, i) =>
          `<div class="finger-pill ${fingers[i] ? 'on' : ''}">${fn}:${fingers[i] || 0}</div>`
        ).join("");
        return `
          <div class="player-card">
            <div class="player-header">
              <span class="player-name">🧙 ${p.player}</span>
              <span class="badge ${p.hand_detected ? 'ok' : ''}">${p.hand_detected ? 'Hand Detected' : 'No Hand'}</span>
            </div>
            <div class="pose-banner">${p.action || 'IDLE'} &nbsp;|&nbsp; ${p.move_name || ''}</div>
            <div class="fingers-row">${pills}</div>
            <div class="zone-pad">
              <div></div><div class="zcell ${dir==='UP'?'active':''}">UP</div><div></div>
              <div class="zcell ${dir==='LEFT'?'active':''}">LEFT</div>
              <div class="zcell ${dir==='CENTER'?'active':''}">STOP</div>
              <div class="zcell ${dir==='RIGHT'?'active':''}">RIGHT</div>
              <div></div><div class="zcell ${dir==='DOWN'?'active':''}">DOWN</div><div></div>
            </div>
          </div>
        `;
      }).join("");
    }

    setInterval(renderPlayers, 3000);
    connectWs();
  </script>
</body>
</html>
"""


def process_http_request(connection: ServerConnection, request: Request) -> Response | None:
    """ถ้าไม่ใช่ WebSocket Upgrade ให้ตอบกลับเป็นหน้าเว็บ Dashboard หรือ Health Check JSON"""
    upgrade = request.headers.get("Upgrade", "").lower()
    if upgrade == "websocket":
        return None  # ปล่อยให้เป็น WebSocket connection ตามปกติ

    if request.path in ("/healthz", "/api/status"):
        status_payload = {
            "status": "ok",
            "active_rooms": {room: len(conns) for room, conns in ROOMS.items() if conns},
            "recent_players": list(LATEST_PLAYERS.keys()),
            "timestamp": time.time(),
        }
        resp = connection.respond(HTTPStatus.OK, json.dumps(status_payload))
        resp.headers["Content-Type"] = "application/json; charset=utf-8"
        return resp

    resp = connection.respond(HTTPStatus.OK, DASHBOARD_HTML)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    return resp


async def handler(websocket: ServerConnection) -> None:
    current_room = "ROOM1"
    ROOMS[current_room].add(websocket)
    print(f"[Cloud Server] WS connected ({websocket.remote_address})")

    try:
        async for raw_msg in websocket:
            try:
                data = json.loads(raw_msg)
            except json.JSONDecodeError:
                continue

            room = str(data.get("room", current_room))
            if room != current_room:
                ROOMS[current_room].discard(websocket)
                current_room = room
                ROOMS[current_room].add(websocket)

            # ถ้าเป็นข้อความขอเข้าดูห้องเฉยๆ ไม่ต้องกระจายต่อ
            if data.get("type") == "spectate":
                continue

            player_key = f"{current_room}:{data.get('player', 'Unknown')}"
            LATEST_PLAYERS[player_key] = data

            peers = [peer for peer in ROOMS[current_room] if peer is not websocket]
            if peers:
                await asyncio.gather(
                    *(peer.send(raw_msg) for peer in peers),
                    return_exceptions=True,
                )
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        ROOMS[current_room].discard(websocket)
        print(f"[Cloud Server] WS disconnected from room '{current_room}'")


async def main_async(host: str, port: int) -> None:
    print(f"[Spell Arena Cloud] Web UI  -> http://localhost:{port}")
    print(f"[Spell Arena Cloud] WS URL  -> ws://localhost:{port}/ws")
    async with websockets.serve(
        handler,
        host,
        port,
        process_request=process_http_request,
    ):
        await asyncio.Future()


def main() -> None:
    default_port = int(os.environ.get("PORT", "8080"))
    parser = argparse.ArgumentParser(description="Spell Arena Cloud Web UI + WebSocket Server")
    parser.add_argument("--host", type=str, default="0.0.0.0")
    parser.add_argument("--port", type=int, default=default_port)
    args = parser.parse_args()
    try:
        asyncio.run(main_async(args.host, args.port))
    except KeyboardInterrupt:
        print("\n[Spell Arena Cloud] Stopped.")


if __name__ == "__main__":
    main()
