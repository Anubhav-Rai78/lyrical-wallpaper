"""Localhost WebSocket snapshot server."""
from __future__ import annotations
import os

import asyncio
import json
import logging
import secrets
from pathlib import Path
from typing import Any
import websockets
from lyricwalld.config import get_config_dir
from lyricwalld.player import MPVPlayer
from lyricwalld.http_api import LocalHttpApiServer

logger = logging.getLogger("lyricwalld.server")

from lyricwalld.config import get_config_dir, get_runtime_dir
from lyricwalld.player import MPVPlayer

logger = logging.getLogger("lyricwalld.server")

def get_or_create_token() -> str:
    runtime_dir = get_runtime_dir()
    try:
        os.chmod(runtime_dir, 0o700)
    except Exception:
        pass
    token_file = runtime_dir / "token"
    if token_file.exists():
        try:
            token = token_file.read_text(encoding="utf-8").strip()
            if token:
                os.chmod(token_file, 0o600)
                return token
        except Exception:
            pass
    token = secrets.token_hex(16)
    if token_file.exists():
        try:
            token_file.unlink()
        except Exception:
            pass
    old_umask = os.umask(0o077)
    try:
        fd = os.open(str(token_file), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, token.encode("utf-8"))
        os.close(fd)
    finally:
        os.umask(old_umask)
    try:
        os.chmod(token_file, 0o600)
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
        self.http_api = LocalHttpApiServer(player, self.token)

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
                    
                    elif action == "play":
                        self.player.play()
                    elif action == "pause":
                        self.player.pause()
                    elif action == "toggle":
                        self.player.pause()
                    elif action == "next":
                        self.player.next_track()
                    elif action == "prev":
                        self.player.prev_track()
                    elif action == "seek":
                        pos = data.get("position_ms")
                        if pos is not None:
                            self.player.seek(float(pos) / 1000.0)
                        elif data.get("position") is not None:
                            self.player.seek(float(data["position"]))
                    elif action == "privacy":
                        priv = data.get("privacy")
                        if priv is not None:
                            self.player.set_privacy(bool(priv))
                        else:
                            self.player.toggle_privacy()
                    elif action in ("script_mode", "script"):
                        mode_arg = data.get("mode") or data.get("script_mode")
                        if mode_arg:
                            if mode_arg.lower() == "toggle":
                                self.player.toggle_script_mode()
                            else:
                                self.player.set_script_mode(mode_arg)
                        else:
                            self.player.toggle_script_mode()

                    elif action in ("load_playlist", "playlist"):
                        source = data.get("source") or data.get("url")
                        if source and hasattr(self.player, "load_playlist"):
                            self.player.load_playlist(source)
                    elif action == "play_index":
                        idx = data.get("index")
                        if idx is not None and hasattr(self.player, "play_index"):
                            self.player.play_index(int(idx))
                    elif action == "resolve_all":
                        if hasattr(self.player, "resolve_all"):
                            self.player.resolve_all()
                    elif action in ("set_romanizer", "romanizer"):
                        backend = data.get("backend") or data.get("mode")
                        if backend and hasattr(self.player, "set_romanizer"):
                            self.player.set_romanizer(backend)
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
                    if getattr(self.player, "privacy_mode", False):
                        status = {
                            "state": "playing" if self.player.is_running() else "stopped",
                            "time_pos": 0.0,
                            "duration": 0.0,
                            "media_title": "",
                            "filename": "",
                            "paused": False,
                            "volume": 0.0,
                        }
                    script_mode = getattr(self.player, "script_mode", "romanized")
                    snapshot = {
                        "type": "state_snapshot",
                        "status": status,
                        "privacy_mode": getattr(self.player, "privacy_mode", False),
                        "script_mode": script_mode,
                        "playing": False if getattr(self.player, "privacy_mode", False) else (status.get("state") == "playing"),
                        "paused": status.get("paused", False),
                        "mode": "plain" if getattr(self.player, "privacy_mode", False) else "synced",
                    }
                    payload = json.dumps(snapshot, ensure_ascii=False)
                    webs = list(self.clients)
                    if webs:
                        await asyncio.gather(
                            *[client.send(payload) for client in webs],
                            return_exceptions=True
                        )
                    await self.http_api.broadcast_sse(snapshot)
            except Exception as exc:
                logger.error("Error in broadcast loop: %s", exc)
            await asyncio.sleep(1.0)

    async def start(self) -> None:
        logger.info("Starting WebSocket server on ws://%s:%d", self.host, self.port)
        self._server = await websockets.serve(self.handler, self.host, self.port)
        await self.http_api.start()
        self._task = asyncio.create_task(self.broadcast_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        await self.http_api.stop()
        logger.info("WebSocket & HTTP API server stopped.")
