"""LyricalWallpaper PyQt6 + QML Desktop Application with Live Daemon WebSocket Sync."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtWebSockets import QWebSocket


def get_config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "lyricwall" / "config.json"


def get_runtime_dir() -> Path:
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if xdg:
        return Path(xdg) / "lyricwall"
    return Path(f"/tmp/lyricwall-{os.getuid()}")


def load_user_config() -> dict:
    p = get_config_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_user_config(updates: dict) -> None:
    p = get_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_user_config()
    cfg.update(updates)
    try:
        p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


class LyricalWallpaperApp(QObject):
    stateChanged = pyqtSignal()
    developerModeChanged = pyqtSignal(bool)
    loadingChanged = pyqtSignal(bool)
    lastPlaylistUrlChanged = pyqtSignal(str)
    wallpaperImagePathChanged = pyqtSignal(str)
    audioEnabledChanged = pyqtSignal(bool)
    autoNextChanged = pyqtSignal(bool)
    cliOutputChanged = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self._dev_mode = False
        self._loading = False
        self._connected = False
        self._audio_enabled = False
        self._auto_next = True
        self._privacy_mode = False
        self._script_mode = "romanized"
        self._lyric_mode = "synced"
        self._playing = False
        self._active_index = 0
        self._position_ms = 0.0
        self._duration_ms = 210000.0
        self._track_title = ""
        self._track_artist = ""
        self._queue: list[dict] = []
        self._lines: list[dict] = []
        self._status_message = ""
        self._cli_output = "Ready."
        self._ws_port = 8765
        self._http_port = 8766

        cfg = load_user_config()
        self._last_playlist_url = cfg.get("last_playlist_url", "")
        self._wallpaper_image_path = cfg.get("wallpaper_image_path", "")

        self._ws = QWebSocket()
        self._ws.connected.connect(self._on_ws_connected)
        self._ws.disconnected.connect(self._on_ws_disconnected)
        self._ws.textMessageReceived.connect(self._on_ws_message)

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setInterval(1500)
        self._reconnect_timer.timeout.connect(self._connect_ws)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(200)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start()

        self._ensure_daemon_and_connect()

    def _read_runtime_auth(self) -> tuple[int, int, str]:
        rdir = get_runtime_dir()
        ws_port, http_port, token = 8765, 8766, ""
        ws_json = rdir / "ws.json"
        if ws_json.exists():
            try:
                data = json.loads(ws_json.read_text(encoding="utf-8"))
                ws_port = int(data.get("ws_port", 8765))
                http_port = int(data.get("http_port", 8766))
            except Exception:
                pass
        tok_file = rdir / "token"
        if tok_file.exists():
            try:
                token = tok_file.read_text(encoding="utf-8").strip()
            except Exception:
                pass
        return ws_port, http_port, token

    def _ensure_daemon_and_connect(self) -> None:
        _, _, token = self._read_runtime_auth()
        if not token:
            try:
                subprocess.Popen(
                    ["systemctl", "--user", "start", "lyricwalld"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
        self._connect_ws()
        self._reconnect_timer.start()

    def _connect_ws(self) -> None:
        if self._connected:
            return
        ws_port, http_port, token = self._read_runtime_auth()
        self._ws_port = ws_port
        self._http_port = http_port
        if not token:
            return
        self._ws.open(QUrl(f"ws://127.0.0.1:{ws_port}/?token={token}"))

    def _on_ws_connected(self) -> None:
        self._connected = True
        self._reconnect_timer.stop()
        self.stateChanged.emit()

    def _on_ws_disconnected(self) -> None:
        self._connected = False
        self.stateChanged.emit()
        if not self._reconnect_timer.isActive():
            self._reconnect_timer.start()

    def _on_tick(self) -> None:
        if self._playing and self._lyric_mode == "synced" and len(self._lines) > 0:
            self._position_ms = min(self._duration_ms, self._position_ms + 200.0)
            self.stateChanged.emit()

    def _on_ws_message(self, raw: str) -> None:
        try:
            data = json.loads(raw)
        except Exception:
            return
        self._connected = True
        self._loading = False
        self._privacy_mode = bool(data.get("privacy_mode", self._privacy_mode))
        self._script_mode = str(data.get("script_mode", self._script_mode))
        self._lyric_mode = str(data.get("lyric_mode", data.get("mode", self._lyric_mode)))
        self._audio_enabled = bool(data.get("audio_enabled", self._audio_enabled))
        self._auto_next = bool(data.get("auto_next", self._auto_next))
        self._playing = bool(data.get("playing", self._playing))
        self._active_index = int(data.get("active_index", self._active_index))
        self._position_ms = float(data.get("position_ms", self._position_ms))
        self._duration_ms = max(1000.0, float(data.get("duration_ms", self._duration_ms)))
        self._track_title = str(data.get("title", ""))
        self._track_artist = str(data.get("artist", ""))
        self._status_message = str(data.get("error", ""))
        if "queue" in data:
            self._queue = list(data["queue"])
        if "lines" in data:
            self._lines = list(data["lines"])
        self.loadingChanged.emit(self._loading)
        self.audioEnabledChanged.emit(self._audio_enabled)
        self.autoNextChanged.emit(self._auto_next)
        self.stateChanged.emit()

    def _send_cmd(self, payload: dict) -> None:
        if self._connected:
            self._ws.sendTextMessage(json.dumps(payload, ensure_ascii=False))
        else:
            self._connect_ws()

    @pyqtProperty(bool, notify=stateChanged)
    def connected(self) -> bool:
        return self._connected

    @pyqtProperty(int, notify=stateChanged)
    def wsPort(self) -> int:
        return self._ws_port

    @pyqtProperty(int, notify=stateChanged)
    def httpPort(self) -> int:
        return self._http_port

    @pyqtProperty(bool, notify=developerModeChanged)
    def developerMode(self) -> bool:
        return self._dev_mode

    @developerMode.setter
    def developerMode(self, val: bool) -> None:
        if self._dev_mode != val:
            self._dev_mode = val
            self.developerModeChanged.emit(val)

    @pyqtProperty(bool, notify=loadingChanged)
    def loading(self) -> bool:
        return self._loading

    @pyqtProperty(bool, notify=audioEnabledChanged)
    def audioEnabled(self) -> bool:
        return self._audio_enabled

    @pyqtProperty(bool, notify=autoNextChanged)
    def autoNext(self) -> bool:
        return self._auto_next

    @pyqtProperty(bool, notify=stateChanged)
    def privacyMode(self) -> bool:
        return self._privacy_mode

    @pyqtProperty(str, notify=stateChanged)
    def scriptMode(self) -> str:
        return self._script_mode

    @pyqtProperty(str, notify=stateChanged)
    def lyricMode(self) -> str:
        return self._lyric_mode

    @pyqtProperty(bool, notify=stateChanged)
    def playing(self) -> bool:
        return self._playing

    @pyqtProperty(int, notify=stateChanged)
    def activeIndex(self) -> int:
        return self._active_index

    @pyqtProperty(int, notify=stateChanged)
    def activeLineIndex(self) -> int:
        if not self._lines:
            return 0
        pos_sec = self._position_ms / 1000.0
        idx = 0
        for i, item in enumerate(self._lines):
            t_sec = item.get("t") if "t" in item else (float(item.get("time_ms", 0)) / 1000.0)
            if pos_sec >= float(t_sec):
                idx = i
            else:
                break
        return idx

    @pyqtProperty(float, notify=stateChanged)
    def positionMs(self) -> float:
        return self._position_ms

    @pyqtProperty(float, notify=stateChanged)
    def durationMs(self) -> float:
        return self._duration_ms

    @pyqtProperty(str, notify=stateChanged)
    def trackTitle(self) -> str:
        return self._track_title

    @pyqtProperty(str, notify=stateChanged)
    def trackArtist(self) -> str:
        return self._track_artist

    @pyqtProperty(str, notify=stateChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @pyqtProperty(str, notify=cliOutputChanged)
    def cliOutput(self) -> str:
        return self._cli_output

    @pyqtProperty("QVariantList", notify=stateChanged)
    def queue(self) -> list[dict]:
        return self._queue

    @pyqtProperty("QVariantList", notify=stateChanged)
    def lines(self) -> list[dict]:
        return self._lines

    @pyqtProperty(str, notify=lastPlaylistUrlChanged)
    def lastPlaylistUrl(self) -> str:
        return self._last_playlist_url

    @lastPlaylistUrl.setter
    def lastPlaylistUrl(self, val: str) -> None:
        if self._last_playlist_url != val:
            self._last_playlist_url = val
            save_user_config({"last_playlist_url": val})
            self.lastPlaylistUrlChanged.emit(val)

    @pyqtProperty(str, notify=wallpaperImagePathChanged)
    def wallpaperImagePath(self) -> str:
        return self._wallpaper_image_path

    @wallpaperImagePath.setter
    def wallpaperImagePath(self, val: str) -> None:
        clean = val.replace("file://", "") if val.startswith("file://") else val
        if self._wallpaper_image_path != clean:
            self._wallpaper_image_path = clean
            save_user_config({"wallpaper_image_path": clean})
            self.wallpaperImagePathChanged.emit(clean)
            if clean:
                self.runCliCommand(f"mask-select {clean}")

    @pyqtSlot(str)
    def setPrivacyImagePath(self, val: str) -> None:
        clean = val.replace("file://", "") if val.startswith("file://") else val
        if clean and os.path.exists(clean):
            cache_dir = Path.home() / ".cache" / "lyricwall"
            cache_dir.mkdir(parents=True, exist_ok=True)
            dest = cache_dir / "privacy_gate.jpg"
            try:
                import shutil
                shutil.copy2(clean, dest)
            except Exception:
                pass

    @pyqtSlot(str)
    def loadPlaylist(self, url: str) -> None:
        clean_url = url.strip()
        if not clean_url:
            return
        self.lastPlaylistUrl = clean_url
        self._loading = True
        self.loadingChanged.emit(True)
        if self._connected:
            self._send_cmd({"action": "load_playlist", "source": clean_url})
        else:
            out = self.runCliCommand(f"start {clean_url}")
            self._loading = False
            self.loadingChanged.emit(False)
            self._status_message = out
            self.stateChanged.emit()
            self._connect_ws()

    @pyqtSlot(int)
    def playIndex(self, index: int) -> None:
        idx = int(index)
        if 0 <= idx < len(self._queue):
            self._active_index = idx
            self._position_ms = 0.0
            self._playing = True
            self._track_title = str(self._queue[idx].get("title", ""))
            self._track_artist = str(self._queue[idx].get("artist", ""))
            self.stateChanged.emit()
        self._send_cmd({"action": "play_index", "index": idx})

    @pyqtSlot()
    def togglePlay(self) -> None:
        self._playing = not self._playing
        self.stateChanged.emit()
        self._send_cmd({"action": "toggle"})

    @pyqtSlot()
    def nextTrack(self) -> None:
        if self._queue and self._active_index + 1 < len(self._queue):
            self.playIndex(self._active_index + 1)
            return
        self._send_cmd({"action": "next"})

    @pyqtSlot()
    def prevTrack(self) -> None:
        if self._queue and self._active_index > 0:
            self.playIndex(self._active_index - 1)
            return
        self._send_cmd({"action": "prev"})

    @pyqtSlot(float)
    def seekMs(self, position_ms: float) -> None:
        self._position_ms = max(0.0, float(position_ms))
        self.stateChanged.emit()
        self._send_cmd({"action": "seek", "position_ms": self._position_ms})

    @pyqtSlot(bool)
    @pyqtSlot(bool)
    def setAudioEnabled(self, enabled: bool) -> None:
        self.setAudio(enabled)
    def setAudio(self, enabled: bool) -> None:
        self._audio_enabled = bool(enabled)
        self.audioEnabledChanged.emit(self._audio_enabled)
        self._send_cmd({"action": "set_audio", "enabled": self._audio_enabled})

    @pyqtSlot(bool)
    def setPrivacyMode(self, enabled: bool) -> None:
        self._privacy_mode = bool(enabled)
        self.stateChanged.emit()
        self._send_cmd({"action": "privacy"})

    @pyqtSlot(str)
    def setScriptMode(self, mode: str) -> None:
        self._script_mode = str(mode)
        self.stateChanged.emit()
        self._send_cmd({"action": "script_mode", "mode": mode})

    @pyqtSlot(str, bool)
    def setWallpaperImage(self, path: str, trim_borders: bool) -> None:
        self.wallpaperImagePath = path

    @pyqtSlot(str)
    def setPrivacyGateImage(self, path: str) -> None:
        self.setPrivacyImagePath(path)

    @pyqtSlot()
    def togglePlayPause(self) -> None:
        self.togglePlay()

    @pyqtSlot(int)
    def setSyncOffsetMs(self, offset_ms: int) -> None:
        save_user_config({"sync_offset_ms": int(offset_ms)})

    @pyqtSlot()
    def resolveAllLyrics(self) -> None:
        self.resolveAll()

    @pyqtSlot()
    def runDoctor(self) -> None:
        self.runCliCommand("doctor")

    @pyqtSlot(str)
    def logStatus(self, msg: str) -> None:
        pass

    @pyqtSlot(bool)
    def setAutoNext(self, enabled: bool) -> None:
        self._auto_next = bool(enabled)
        self.autoNextChanged.emit(self._auto_next)
        self._send_cmd({"action": "auto_next", "enabled": self._auto_next})

    @pyqtSlot()
    def togglePrivacy(self) -> None:
        self._send_cmd({"action": "privacy"})

    @pyqtSlot()
    def toggleScript(self) -> None:
        self._send_cmd({"action": "script_mode", "mode": "toggle"})

    @pyqtSlot()
    def resolveAll(self) -> None:
        self._send_cmd({"action": "resolve_all"})

    @pyqtSlot()
    def applyWallpaper(self) -> None:
        self.runCliCommand("wallpaper-install")

    @pyqtSlot()
    def revertWallpaper(self) -> None:
        self.runCliCommand("wallpaper-revert")

    @pyqtSlot(str, result=str)
    def runCliCommand(self, cmd_str: str) -> str:
        cli_path = Path.home() / ".local" / "bin" / "lyricwallctl"
        if not cli_path.exists():
            cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"
        parts = [sys.executable, str(cli_path)] + cmd_str.split()
        try:
            res = subprocess.run(parts, capture_output=True, text=True, timeout=20)
            out = res.stdout.strip() or res.stderr.strip() or "[ok]"
        except Exception as exc:
            out = f"[error] {exc}"
        self._cli_output = out
        self.cliOutputChanged.emit(out)
        return out


LyricWallApp = LyricalWallpaperApp


def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setApplicationName("LyricalWallpaper")
    app.setOrganizationName("LyricalWallpaper")

    engine = QQmlApplicationEngine()
    backend = LyricalWallpaperApp()
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("bridge", backend)

    qml_path = Path(__file__).resolve().parent / "ui" / "MainWindow.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))

    if not engine.rootObjects():
        print("[error] Failed to load MainWindow.qml", file=sys.stderr)
        return 1

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
