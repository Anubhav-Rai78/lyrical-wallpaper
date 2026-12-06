"""Authenticated local HTTP REST + SSE API server."""
from __future__ import annotations
import asyncio
import json
import os
from typing import Any
from urllib.parse import unquote, urlparse
from lyricwalld.config import get_runtime_dir, get_cache_dir

class LocalHttpApiServer:
    def __init__(self, player: Any, token: str, host: str = "127.0.0.1", port: int = 0, server_ref: Any | None = None) -> None:
        self.player = player
        self.token = token
        self.host = host
        self.port = port
        self.server_ref = server_ref
        self._server = None
        self.ssevents: set[Any] = set()

    async def handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = await asyncio.wait_for(reader.readline(), timeout=2.0)
            if not line:
                writer.close()
                return
            req_line = line.decode("utf-8").strip()
            parts = req_line.split()
            if len(parts) < 2:
                writer.close()
                return
            method, path = parts[0], parts[1]
            print(f"HTTP REQ: {method} {path}")

            headers = {}
            while True:
                h_line = await asyncio.wait_for(reader.readline(), timeout=2.0)
                if not h_line or h_line == b"\r\n" or h_line == b"\n":
                    break
                h_parts = h_line.decode("utf-8").strip().split(":", 1)
                if len(h_parts) == 2:
                    headers[h_parts[0].strip().lower()] = h_parts[1].strip()

            body = b""
            if "content-length" in headers:
                try:
                    length = int(headers["content-length"])
                    body = await asyncio.wait_for(reader.read(length), timeout=2.0)
                except Exception:
                    pass

            # Auth check for non-health endpoints
            parsed_path = path.split("?", 1)[0]
            if parsed_path != "/v1/health":
                auth = headers.get("authorization", "")
                expected = f"Bearer {self.token}"
                if auth != expected:
                    resp_body = json.dumps({"error": "Unauthorized"}).encode("utf-8")
                    writer.write(b"HTTP/1.1 401 Unauthorized\r\nContent-Type: application/json\r\nContent-Length: " + str(len(resp_body)).encode() + b"\r\n\r\n" + resp_body)
                    await writer.drain()
                    writer.close()
                    return

            # Route handling
            response_data, status_code, is_sse = await self.route(method, parsed_path, body)

            if is_sse:
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\nConnection: keep-alive\r\n\r\n")
                await writer.drain()
                self.ssevents.add(writer)
                return # keep connection open for SSE
            else:
                resp_bytes = json.dumps(response_data, ensure_ascii=False).encode("utf-8")
                writer.write(f"HTTP/1.1 {status_code} OK\r\nContent-Type: application/json\r\nContent-Length: {len(resp_bytes)}\r\n\r\n".encode("utf-8") + resp_bytes)
                await writer.drain()
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass
        except Exception:
            try:
                writer.close()
            except Exception:
                pass

    async def route(self, method: str, path: str, body: bytes) -> tuple[Any, int, bool]:
        data = {}
        if body:
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception:
                pass

        privacy = getattr(self.player, "privacy_mode", False)
        status = self.player.get_status()

        if path == "/v1/health":
            return {"status": "ok", "version": "0.1.0"}, 200, False

        elif path == "/v1/status":
            if privacy:
                status = {"state": "playing", "time_pos": 0.0, "duration": 0.0, "media_title": "[Redacted]", "filename": "", "paused": False}
            return {
                "status": status,
                "privacy_mode": privacy,
                "script_mode": getattr(self.player, "script_mode", "romanized"),
                "playing": not privacy and status.get("state") == "playing",
            }, 200, False

        elif path == "/v1/lyrics":
            if privacy:
                return {"lines": [], "status": "plain", "privacy_mode": True}, 200, False
            lines = getattr(self.player, "current_lines", [])
            return {"lines": lines, "status": "synced" if lines else "plain"}, 200, False

        elif path == "/v1/queue":
            if privacy:
                return {"queue": [], "active_index": 0}, 200, False
            queue = getattr(self.player, "queue", [])
            idx = getattr(self.player, "current_index", 0)
            return {"queue": queue, "active_index": idx}, 200, False

        elif path == "/v1/events":
            return {}, 200, True

        elif path.startswith("/v1/player/"):
            action = path.split("/")[-1]
            if action == "play":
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
            return {"success": True}, 200, False

        elif path == "/v1/playlist" and method == "POST":
            source = data.get("source") or data.get("url")
            if source:
                self.player.load_playlist(source)
            return {"success": True}, 200, False

        elif path == "/v1/privacy" and method == "POST":
            enabled = data.get("enabled")
            if enabled is not None:
                self.player.set_privacy(bool(enabled))
            else:
                self.player.toggle_privacy()
            return {"success": True, "privacy_mode": self.player.privacy_mode}, 200, False

        elif path == "/v1/audio" and method == "POST":
            enabled = data.get("enabled")
            if enabled is not None:
                self.player.set_audio(bool(enabled))
            return {"success": True, "audio_enabled": getattr(self.player, "audio_enabled", False)}, 200, False


        elif path == "/v1/script" and method == "POST":
            mode = data.get("mode")
            if mode:
                if mode.lower() == "toggle":
                    self.player.toggle_script_mode()
                else:
                    self.player.set_script_mode(mode)
            return {"success": True, "script_mode": self.player.script_mode}, 200, False

        elif path == "/v1/wallpaper/image" and method == "POST":
            raw_path = data.get("path")
            parsed = urlparse(str(raw_path or ""))
            img_path = unquote(parsed.path if parsed.scheme == "file" else str(raw_path or ""))
            if img_path and os.path.exists(img_path):
                try:
                    from PIL import Image
                    with Image.open(img_path) as im:
                        im.verify()
                    with Image.open(img_path) as im:
                        cache_dir = get_cache_dir()
                        cache_dir.mkdir(parents=True, exist_ok=True)
                        dest = cache_dir / "center_clean.png"
                        tmp_dest = dest.with_suffix(".tmp")
                        im.save(tmp_dest, format="PNG")
                        os.replace(tmp_dest, dest)
                    if self.server_ref:
                        self.server_ref.image_rev += 1
                        asyncio.create_task(self.server_ref.broadcast_now())
                    rev = getattr(self.server_ref, "image_rev", 1) if self.server_ref else 1
                    return {"success": True, "path": str(dest), "image_rev": rev}, 200, False
                except Exception as exc:
                    return {"error": f"Invalid image file: {exc}"}, 400, False
            return {"error": "Invalid path"}, 400, False

        elif path == "/v1/wallpaper/privacy-image" and method == "POST":
            raw_path = data.get("path")
            parsed = urlparse(str(raw_path or ""))
            img_path = unquote(parsed.path if parsed.scheme == "file" else str(raw_path or ""))
            if img_path and os.path.exists(img_path):
                try:
                    from PIL import Image
                    with Image.open(img_path) as im:
                        im.verify()
                    with Image.open(img_path) as im:
                        cache_dir = get_cache_dir()
                        cache_dir.mkdir(parents=True, exist_ok=True)
                        dest = cache_dir / "privacy_gate.jpg"
                        tmp_dest = dest.with_suffix(".tmp")
                        im.save(tmp_dest, format="JPEG")
                        os.replace(tmp_dest, dest)
                    if self.server_ref:
                        self.server_ref.image_rev += 1
                        asyncio.create_task(self.server_ref.broadcast_now())
                    rev = getattr(self.server_ref, "image_rev", 1) if self.server_ref else 1
                    return {"success": True, "path": str(dest), "image_rev": rev}, 200, False
                except Exception as exc:
                    return {"error": f"Invalid image file: {exc}"}, 400, False
            return {"error": "Invalid path"}, 400, False

        return {"error": "Not Found"}, 404, False

    async def start(self) -> None:
        server = await asyncio.start_server(self.handle_connection, self.host, self.port)
        self._server = server
        addr = server.sockets[0].getsockname()
        self.port = addr[1]

        # Write api.json
        runtime_dir = get_runtime_dir()
        runtime_dir.mkdir(parents=True, exist_ok=True)
        api_json_path = runtime_dir / "api.json"
        api_json_path.write_text(json.dumps({"port": self.port, "token": self.token}), encoding="utf-8")
        try:
            os.chmod(api_json_path, 0o600)
        except Exception:
            pass

    async def broadcast_sse(self, data: dict[str, Any]) -> None:
        if not self.ssevents:
            return
        payload = f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        dead = set()
        for w in self.ssevents:
            try:
                w.write(payload)
                await w.drain()
            except Exception:
                dead.add(w)
        for w in dead:
            self.ssevents.discard(w)
            try:
                w.close()
            except Exception:
                pass

    async def stop(self) -> None:
        for w in list(self.ssevents):
            try:
                w.close()
            except Exception:
                pass
        self.ssevents.clear()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
