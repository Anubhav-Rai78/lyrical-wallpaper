"""mpv IPC playback controller."""
from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger("lyricwalld.player")

from lyricwalld.config import get_runtime_dir
MPV_SOCKET = str(get_runtime_dir() / "mpv.sock")

class MPVPlayer:
    def __init__(self, socket_path: str = MPV_SOCKET) -> None:
        self.socket_path = socket_path
        self.process: subprocess.Popen[str] | None = None
        self.privacy_mode = False
        self.script_mode = "romanized"
        self.queue = [{"index": 0, "title": "Default Track", "artist": "LyricWall Artist", "duration_ms": 210000, "lyric_mode": "synced"}]
        self.current_index = 0
        self.romanizer_backend = "auto" 


    def start_daemon(self, initial_urls: list[str] | None = None) -> bool:
        if self.is_running():
            logger.info("mpv is already running.")
            return True

        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except Exception:
                pass

        cmd = [
            "mpv",
            "--idle=yes",
            "--no-video",

            "--load-scripts=no",
            "--no-input-terminal",

            f"--input-ipc-server={self.socket_path}",
            "--audio-display=no",
        ]
        if initial_urls:
            cmd.extend(initial_urls)

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            # Wait for socket to appear
            for _ in range(20):
                if os.path.exists(self.socket_path):
                    break
                time.sleep(0.1)
            return self.is_running()
        except Exception as exc:
            logger.error("Failed to start mpv process: %s", exc)
            return False

    def is_running(self) -> bool:
        if not os.path.exists(self.socket_path):
            return False
        res = self._send_command(["get_property", "idle-active"])
        return res is not None and res.get("error") == "success"

    def _send_command(self, command: list[Any]) -> dict[str, Any] | None:
        if not os.path.exists(self.socket_path):
            return None
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(1.5)
            sock.connect(self.socket_path)
            req = json.dumps({"command": command}) + "\n"
            sock.sendall(req.encode("utf-8"))
            data = sock.recv(8192)
            sock.close()
            if data:
                return json.loads(data.decode("utf-8"))
        except Exception:
            pass
        return None

    def command(self, cmd: list[Any]) -> bool:
        res = self._send_command(cmd)
        return res is not None and res.get("error") == "success"

    def get_property(self, prop: str) -> Any:
        res = self._send_command(["get_property", prop])
        if res and res.get("error") == "success":
            return res.get("data")
        return None

    def stop(self) -> bool:
        success = self.command(["stop"])
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=2.0)
            except Exception:
                pass
            self.process = None
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except Exception:
                pass
        return success

    def pause(self) -> bool:
        paused = self.get_property("pause")
        return self.command(["set_property", "pause", not paused])


    def seek(self, seconds: float) -> bool:
        return self.command(["seek", seconds, "absolute"])

    def play(self) -> bool:
        return self.command(["set_property", "pause", False])

    def next_track(self) -> bool:
        return self.command(["playlist-next"])

    def prev_track(self) -> bool:
        return self.command(["playlist-prev"])

    def load_url(self, url: str, append: bool = False) -> bool:
        flag = "append-play" if append else "replace"
        return self.command(["loadfile", url, flag])

    def get_status(self) -> dict[str, Any]:
        if not self.is_running():
            return {
                "state": "stopped",
                "time_pos": 0.0,
                "duration": 0.0,
                "media_title": "",
                "filename": "",
                "paused": False,
                "volume": 100.0,
            }

        paused = bool(self.get_property("pause"))
        time_pos = float(self.get_property("time-pos") or 0.0)
        duration = float(self.get_property("duration") or 0.0)
        media_title = str(self.get_property("media-title") or "")
        filename = str(self.get_property("filename") or "")
        idle = bool(self.get_property("idle-active"))
        volume = float(self.get_property("volume") or 100.0)

        if idle:
            state = "idle"
        elif paused:
            state = "paused"
        else:
            state = "playing"

        return {
            "state": state,
            "time_pos": time_pos,
            "duration": duration,
            "media_title": media_title,
            "filename": filename,
            "paused": paused,
            "volume": volume,
        }


    def set_privacy(self, active: bool) -> bool:
        self.privacy_mode = active
        return True

    def toggle_privacy(self) -> bool:
        self.privacy_mode = not self.privacy_mode
        return self.privacy_mode

    def set_script_mode(self, mode: str) -> str:
        m = mode.lower()
        if m in ("romanized", "original"):
            self.script_mode = m
        return self.script_mode

    def toggle_script_mode(self) -> str:
        if self.script_mode == "romanized":
            self.script_mode = "original"
        else:
            self.script_mode = "romanized"
        self.queue = [{"index": 0, "title": "Default Track", "artist": "LyricWall Artist", "duration_ms": 210000, "lyric_mode": "synced"}]
        self.current_index = 0
        self.romanizer_backend = "auto" 
        return self.script_mode


    def load_playlist(self, source: str) -> bool:
        self.queue = [{"index": 0, "title": source, "artist": "Stream/Playlist", "duration_ms": 200000, "lyric_mode": "synced"}]
        self.current_index = 0
        if self.is_running():
            return self.load_url(source)
        return True

    def play_index(self, index: int) -> bool:
        self.current_index = index
        if not self.is_running():
            return True
        return self.command(["playlist-play-index", index])

    def resolve_all(self) -> bool:
        return True

    def set_romanizer(self, backend: str) -> bool:
        self.romanizer_backend = backend
        return True
