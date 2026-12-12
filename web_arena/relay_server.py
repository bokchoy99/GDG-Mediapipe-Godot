"""
relay_server.py - WebSocket Relay & Web Arena Server (Batch 3)
==============================================================
รันคำสั่งเดียวเพื่อเปิดทั้ง:
  1. Web Arena (HTTP): http://localhost:8080
  2. WebSocket Relay : ws://localhost:8765

วิธีใช้งาน:
  python web_arena/relay_server.py
"""

import argparse
import asyncio
import functools
import http.server
import json
import threading
from pathlib import Path
from typing import Dict, Set, Any

import websockets
from websockets.asyncio.server import ServerConnection


class RoomState:
    def __init__(self) -> None:
        self.arenas: Set[ServerConnection] = set()
        # slot (1 or 2) -> {"ws": ServerConnection, "player": str}
        self.slots: Dict[int, Dict[str, Any]] = {}


ROOMS: Dict[str, RoomState] = {}


def get_room(room_id: str) -> RoomState:
    key = room_id.strip().upper() or "KMUTT1"
    if key not in ROOMS:
        ROOMS[key] = RoomState()
    return ROOMS[key]


async def broadcast_room_state(room_id: str) -> None:
    room = get_room(room_id)
    p1 = room.slots.get(1)
    p2 = room.slots.get(2)
    msg = json.dumps({
        "type": "room_state",
        "room": room_id,
        "p1": p1["player"] if p1 else None,
        "p1_id": p1.get("player_id", "") if p1 else "",
        "p2": p2["player"] if p2 else None,
        "p2_id": p2.get("player_id", "") if p2 else "",
    })
    dead = []
    for ws in room.arenas:
        try:
            await ws.send(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        room.arenas.discard(ws)


async def handle_ws(ws: ServerConnection) -> None:
    joined_room: str = ""
    role: str = ""
    assigned_slot: int = 0

    try:
        async for raw in ws:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_type = data.get("type", "")

            if msg_type == "join":
                joined_room = str(data.get("room", "KMUTT1")).strip().upper() or "KMUTT1"
                role = str(data.get("role", "arena"))
                room = get_room(joined_room)

                if role == "arena":
                    room.arenas.add(ws)
                    await broadcast_room_state(joined_room)
                elif role == "controller":
                    player_name = str(data.get("player", "ผู้เล่น")).strip() or "ผู้เล่น"
                    player_id = str(data.get("player_id", "")).strip().upper()

                    # ถ้า PlayerID เดิม reconnect ให้ใช้ slot เดิม
                    if player_id and 1 in room.slots and room.slots[1].get("player_id") == player_id:
                        assigned_slot = 1
                    elif player_id and 2 in room.slots and room.slots[2].get("player_id") == player_id:
                        assigned_slot = 2
                    elif 1 not in room.slots:
                        assigned_slot = 1
                    elif 2 not in room.slots:
                        assigned_slot = 2
                    else:
                        assigned_slot = 2

                    room.slots[assigned_slot] = {"ws": ws, "player": player_name, "player_id": player_id}
                    await ws.send(json.dumps({
                        "type": "assigned",
                        "room": joined_room,
                        "slot": assigned_slot,
                        "player": player_name,
                        "player_id": player_id,
                    }))
                    print(f"[Relay] Room {joined_room}: P{assigned_slot} ({player_name} / {player_id}) connected")
                    await broadcast_room_state(joined_room)

            elif msg_type == "gesture" and role == "controller" and joined_room:
                room = get_room(joined_room)
                slot_info = room.slots.get(assigned_slot, {})
                out_msg = json.dumps({
                    "type": "gesture",
                    "slot": assigned_slot,
                    "player": slot_info.get("player", f"P{assigned_slot}"),
                    "player_id": slot_info.get("player_id", ""),
                    "action": data.get("action", "IDLE"),
                    "move_name": data.get("move_name", ""),
                    "fingers": data.get("fingers", [0, 0, 0, 0, 0]),
                    "hand_detected": data.get("hand_detected", False),
                    "frame": data.get("frame", ""),
                })
                dead = []
                for arena_ws in room.arenas:
                    try:
                        await arena_ws.send(out_msg)
                    except Exception:
                        dead.append(arena_ws)
                for d in dead:
                    room.arenas.discard(d)

    except websockets.ConnectionClosed:
        pass
    finally:
        if joined_room and joined_room in ROOMS:
            room = ROOMS[joined_room]
            if role == "arena":
                room.arenas.discard(ws)
            elif role == "controller" and assigned_slot in room.slots:
                if room.slots[assigned_slot].get("ws") == ws:
                    del room.slots[assigned_slot]
                    print(f"[Relay] Room {joined_room}: P{assigned_slot} disconnected")
            await broadcast_room_state(joined_room)


def start_http_server(http_port: int, directory: str) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=directory)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", http_port), handler)
    print(f"[HTTP] Web Arena ready at: http://localhost:{http_port}")
    httpd.serve_forever()


async def main_async(ws_port: int, http_port: int) -> None:
    web_dir = str(Path(__file__).resolve().parent)
    http_thread = threading.Thread(target=start_http_server, args=(http_port, web_dir), daemon=True)
    http_thread.start()

    print(f"[WS]   WebSocket Relay listening on ws://0.0.0.0:{ws_port}")
    async with websockets.serve(handle_ws, "0.0.0.0", ws_port):
        await asyncio.Future()


def main() -> None:
    parser = argparse.ArgumentParser(description="Spell Arena Duel - WebSocket Relay & Web Server")
    parser.add_argument("--ws-port", type=int, default=8765, help="WebSocket port (default: 8765)")
    parser.add_argument("--http-port", type=int, default=8080, help="HTTP Web Arena port (default: 8080)")
    args = parser.parse_args()
    try:
        asyncio.run(main_async(args.ws_port, args.http_port))
    except KeyboardInterrupt:
        print("\n[Server] Stopped.")


if __name__ == "__main__":
    main()
