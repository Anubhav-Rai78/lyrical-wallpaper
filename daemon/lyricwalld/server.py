"""Localhost WebSocket snapshot server."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
from pathlib import Path
from typing import Any
import websockets
from lyricwalld.config import get_config_dir
from lyricwalld.player import MPVPlayer

logger = logging.getLogger("lyricwalld.server")

TOKEN_FILE = get_config_dir() / "token"

def get_or_create_token() -> str:
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    if TOKEN_FILE.exists():
        try:
            token = TOKEN_FILE.read_text(encoding="utf-8").strip()
            if token:
                return token
        except Exception:
            pass
    token = secrets.token_hex(16)
    try:
        TOKEN_FILE.write_text(token, encoding="utf-8")
    except Exception:
        pass
    return token

class WebSocketSnapshotServer:
    def __init__(self, player: MPVPlayer, host: str = "127.0.0.1", port: int = 8765) -> None:
        self.player = player
        self.host = host
        self.port = port
        self.token = get_or_create_token()
        self.clients: set[Any] = set()
        self._server = None
        self._task = None

    async def register(self, websocket: Any) -> bool:
        try:
            path = getattr(websocket, "path", "") or getattr(websocket, "request", None) and getattr(websocket.request, "path", "") or ""
            authenticated = False
            if f"token={self.token}" in str(path):
                authenticated = True
            else:
                try:
                    msg = await asyncio.wait_for(websocket.recv(), timeout=2.0)
                    data = json.loads(msg)
                    if data.get("token") == self.token:
                        authenticated = True
                except Exception:
                    pass

            if not authenticated:
                try:
                    await websocket.close(code=4001, reason="Unauthorized")
                except Exception:
                    pass
                return False

            self.clients.add(websocket)
            logger.info("WebSocket client connected")
            return True
        except Exception as exc:
            logger.error("Error during websocket registration: %s", exc)
            return False

    async def unregister(self, websocket: Any) -> None:
        self.clients.discard(websocket)
        logger.info("WebSocket client disconnected")

    async def handler(self, websocket: Any) -> None:
        if not await self.register(websocket):
            return
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    action = data.get("action")
                    if action == "pause":
                        self.player.pause()
                    elif action == "next":
                        self.player.next_track()
                    elif action == "stop":
                        self.player.stop()
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            await self.unregister(websocket)


    async def broadcast_loop(self) -> None:
        while True:
            try:
                if self.clients:
                    status = self.player.get_status()
                    snapshot = {
                        "type": "state_snapshot",
                        "status": status,
                    }
                    payload = json.dumps(snapshot, ensure_ascii=False)
                    webs = list(self.clients)
                    if webs:
                        await asyncio.gather(
                            *[client.send(payload) for client in webs],
                            return_exceptions=True
                        )
            except Exception as exc:
                logger.error("Error in broadcast loop: %s", exc)
            await asyncio.sleep(1.0)

    async def start(self) -> None:
        logger.info("Starting WebSocket server on ws://%s:%d", self.host, self.port)
        self._server = await websockets.serve(self.handler, self.host, self.port)
        self._task = asyncio.create_task(self.broadcast_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        logger.info("WebSocket server stopped.")

