"""Localhost WebSocket snapshot server."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import time
from typing import Any

import websockets

from lyricwalld.config import get_runtime_dir
from lyricwalld.http_api import LocalHttpApiServer
from lyricwalld.player import MPVPlayer

logger = logging.getLogger("lyricwalld.server")


def get_or_create_token() -> str:
    runtime_dir = get_runtime_dir()
    runtime_dir.mkdir(parents=True, exist_ok=True)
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
        self.image_rev = int(time.time())
        self.http_api = LocalHttpApiServer(player, self.token, server_ref=self)
        self._track_gen = 1
        self._last_state_sig: tuple[Any, ...] | None = None
        self._last_heartbeat_mono = 0.0

    def build_snapshot(self) -> dict[str, Any]:
        status = self.player.get_status()
        privacy = bool(getattr(self.player, "privacy_mode", False))
        queue = list(getattr(self.player, "queue", []))
        active_index = int(getattr(self.player, "current_index", 0))
        active_track = queue[active_index] if 0 <= active_index < len(queue) else {}

        title = "" if privacy else (status.get("media_title") or active_track.get("title") or "")
        artist = "" if privacy else (active_track.get("artist") or "")
        lines = [] if privacy else list(getattr(self.player, "current_lines", []))
        safe_queue = (
            [{"index": i, "title": "[Redacted]", "artist": "", "lyric_mode": "plain"} for i in range(len(queue))]
            if privacy
            else [
                {
                    "index": t.get("index", i),
                    "id": t.get("id", ""),
                    "title": t.get("title", ""),
                    "artist": t.get("artist", ""),
                    "duration_ms": t.get("duration_ms", 0),
                    "lyric_mode": t.get("lyric_mode", "pending"),
                }
                for i, t in enumerate(queue)
            ]
        )
        position_ms = float(getattr(self.player, "position_ms", status.get("time_pos", 0.0) * 1000.0))
        duration_ms = float(getattr(self.player, "duration_ms", status.get("duration", 0.0) * 1000.0))
        playing = False if privacy else bool(getattr(self.player, "playing", status.get("state") == "playing"))
        paused = bool(getattr(self.player, "paused", status.get("paused", False)))
        lyric_mode = "plain" if privacy else str(active_track.get("lyric_mode") or ("synced" if lines else "plain"))

        return {
            "type": "state_snapshot",
            "track_gen": self._track_gen,
            "status": {
                "state": "playing" if playing else "stopped",
                "time_pos": position_ms / 1000.0,
                "duration": duration_ms / 1000.0,
                "media_title": title,
                "filename": "" if privacy else status.get("filename", ""),
                "paused": paused,
                "volume": 0.0 if privacy else status.get("volume", 100.0),
            },
            "title": title,
            "artist": artist,
            "privacy_mode": privacy,
            "script_mode": getattr(self.player, "script_mode", "romanized"),
            "audio_enabled": bool(getattr(self.player, "audio_enabled", False)),
            "auto_next": bool(getattr(self.player, "auto_next", True)),
            "position": position_ms / 1000.0,
            "position_ms": position_ms,
            "duration_ms": duration_ms,
            "lines": lines,
            "queue": safe_queue,
            "active_index": active_index,
            "playing": playing,
            "paused": paused,
            "mode": lyric_mode,
            "lyric_mode": lyric_mode,
            "image_rev": self.image_rev,
            "error": getattr(self.player, "last_error", ""),
        }

    def _compute_state_sig(self) -> tuple[Any, ...]:
        q = getattr(self.player, "queue", [])
        idx = int(getattr(self.player, "current_index", 0))
        lines = getattr(self.player, "current_lines", [])
        first_txt = lines[0].get("text", "") if lines else ""
        last_txt = lines[-1].get("text", "") if lines else ""
        return (
            idx,
            len(q),
            int(getattr(self.player, "queue_rev", 0)),
            bool(getattr(self.player, "playing", False)),
            bool(getattr(self.player, "paused", False)),
            bool(getattr(self.player, "privacy_mode", False)),
            str(getattr(self.player, "script_mode", "romanized")),
            bool(getattr(self.player, "audio_enabled", False)),
            bool(getattr(self.player, "auto_next", True)),
            len(lines),
            first_txt,
            last_txt,
            str(getattr(self.player, "last_error", "")),
        )

    async def broadcast_now(self) -> None:
        self._track_gen += 1
        self._last_state_sig = self._compute_state_sig()
        self._last_heartbeat_mono = time.monotonic()
        snapshot = self.build_snapshot()
        payload = json.dumps(snapshot, ensure_ascii=False)
        if self.clients:
            await asyncio.gather(*(c.send(payload) for c in list(self.clients)), return_exceptions=True)
        await self.http_api.broadcast_sse(snapshot)

    async def broadcast_time_sync(self) -> None:
        now_m = time.monotonic()
        if now_m - self._last_heartbeat_mono < 1.2:
            return
        self._last_heartbeat_mono = now_m
        if not self.clients:
            return
        msg = json.dumps({
            "type": "time_sync",
            "track_gen": self._track_gen,
            "position_ms": float(getattr(self.player, "position_ms", 0.0)),
            "duration_ms": float(getattr(self.player, "duration_ms", 0.0)),
            "playing": bool(getattr(self.player, "playing", False)),
            "paused": bool(getattr(self.player, "paused", False)),
        })
        await asyncio.gather(*(c.send(msg) for c in list(self.clients)), return_exceptions=True)

    async def register(self, websocket: Any) -> bool:
        try:
            path = (
                getattr(websocket, "path", "")
                or (getattr(websocket, "request", None) and getattr(websocket.request, "path", ""))
                or ""
            )
            authenticated = f"token={self.token}" in str(path)
            if not authenticated:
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
            await websocket.send(json.dumps(self.build_snapshot(), ensure_ascii=False))
            return True
        except Exception as exc:
            logger.error("Error during websocket registration: %s", exc)
            return False

    async def unregister(self, websocket: Any) -> None:
        self.clients.discard(websocket)

    async def handler(self, websocket: Any) -> None:
        if not await self.register(websocket):
            return
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    action = data.get("action") or data.get("cmd")
                    if action == "play":
                        self.player.play()
                    elif action == "pause":
                        self.player.pause()
                    elif action == "toggle":
                        if getattr(self.player, "playing", False) and not getattr(self.player, "paused", False):
                            self.player.pause()
                        else:
                            self.player.play()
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
                        elif data.get("seconds") is not None:
                            self.player.seek(float(data["seconds"]))
                    elif action == "privacy":
                        priv = data.get("privacy") if "privacy" in data else data.get("enabled")
                        if priv is not None:
                            self.player.set_privacy(bool(priv))
                        else:
                            self.player.toggle_privacy()
                    elif action in ("script_mode", "script"):
                        mode_arg = data.get("mode") or data.get("script_mode")
                        if mode_arg and mode_arg.lower() != "toggle":
                            self.player.set_script_mode(mode_arg)
                        else:
                            self.player.toggle_script_mode()
                    elif action in ("load_playlist", "playlist"):
                        source = data.get("source") or data.get("url")
                        if source and hasattr(self.player, "load_playlist"):
                            async def _bg_load(src: str = str(source)) -> None:
                                await asyncio.to_thread(self.player.load_playlist, src)
                                await self.broadcast_now()
                            asyncio.create_task(_bg_load())
                    elif action == "play_index":
                        idx = data.get("index")
                        if idx is not None and hasattr(self.player, "play_index"):
                            self.player.play_index(int(idx))
                    elif action == "resolve_all":
                        if hasattr(self.player, "resolve_all"):
                            async def _bg_resolve() -> None:
                                await asyncio.to_thread(self.player.resolve_all)
                                await self.broadcast_now()
                            asyncio.create_task(_bg_resolve())
                    elif action in ("set_romanizer", "romanizer"):
                        backend = data.get("backend") or data.get("mode")
                        if backend and hasattr(self.player, "set_romanizer"):
                            self.player.set_romanizer(backend)
                    elif action in ("set_audio", "audio"):
                        enabled = data.get("enabled")
                        if enabled is not None:
                            self.player.set_audio(bool(enabled))
                    elif action == "auto_next":
                        enabled = data.get("enabled")
                        if enabled is not None and hasattr(self.player, "set_auto_next"):
                            self.player.set_auto_next(bool(enabled))
                    elif action == "stop":
                        self.player.stop()
                    await self.broadcast_now()
                except Exception as exc:
                    logger.warning("Command error: %s", exc)
        except Exception:
            pass
        finally:
            await self.unregister(websocket)

    async def broadcast_loop(self) -> None:
        while True:
            try:
                sig = self._compute_state_sig()
                if sig != self._last_state_sig:
                    if self.clients or self.http_api.ssevents:
                        await self.broadcast_now()
                    else:
                        self._track_gen += 1
                        self._last_state_sig = sig
                elif self.clients and getattr(self.player, "playing", False):
                    await self.broadcast_time_sync()
            except Exception as exc:
                logger.error("Error in broadcast loop: %s", exc)
            sleep_sec = 0.25 if getattr(self.player, "playing", False) else 1.5
            await asyncio.sleep(sleep_sec)

    def _write_secure_file(self, path, content: str) -> None:
        old_umask = os.umask(0o077)
        try:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.write(fd, content.encode("utf-8"))
            os.close(fd)
        finally:
            os.umask(old_umask)
        try:
            os.chmod(path, 0o600)
        except Exception:
            pass

    async def start(self) -> None:
        logger.info("Starting WebSocket server on ws://%s:%d", self.host, self.port)
        self._server = await websockets.serve(self.handler, self.host, self.port)
        await self.http_api.start()

        runtime_dir = get_runtime_dir()
        runtime_dir.mkdir(parents=True, exist_ok=True)
        http_port = getattr(self.http_api, "port", 8766)
        self._write_secure_file(
            runtime_dir / "ws.json",
            json.dumps({"ws_port": self.port, "http_port": http_port}, indent=2),
        )
        from lyricwalld.config import load_config
        wp_img = load_config().get("wallpaper_image_path", "/home/anubhav/Pictures/Camera/white border.png")
        self._write_secure_file(
            runtime_dir / "runtime.ini",
            f"[General]\ntoken={self.token}\nwsPort={self.port}\nhttpPort={http_port}\nwallpaperImage={wp_img}\nimageRev={self.image_rev}\n",
        )
        self._task = asyncio.create_task(self.broadcast_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        await self.http_api.stop()
        for name in ("ws.json", "runtime.ini"):
            try:
                p = get_runtime_dir() / name
                if p.exists():
                    p.unlink()
            except Exception:
                pass
