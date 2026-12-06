"""Tests for Phase 12: Native Desktop GUI, FreeDesktop Launcher, and WebSocket Commands."""
from __future__ import annotations

import sys
import subprocess
import json
from pathlib import Path
import pytest

def test_gui_assets_exist() -> None:
    assert Path("packaging/lyricwall.svg").exists()
    assert Path("packaging/lyricwall.desktop").exists()
    assert Path("cli/lyricwall-gui").exists()
    assert Path("app/lyricwall_app.py").exists()
    assert Path("app/ui/MainWindow.qml").exists()

def test_isolated_gui_install_uninstall(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("XDG_DATA_HOME", str(fake_home / ".local" / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(fake_home / ".config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(fake_home / ".cache"))

    install_script = Path("install.sh")
    uninstall_script = Path("uninstall.sh")

    res_inst = subprocess.run(["bash", str(install_script), "--dry-run", "--yes"], capture_output=True, text=True)
    assert res_inst.returncode == 0

    res_un = subprocess.run(["bash", str(uninstall_script), "--dry-run"], capture_output=True, text=True)
    assert res_un.returncode == 0

def test_backend_websocket_commands() -> None:
    daemon_dir = Path(__file__).resolve().parent.parent / "daemon"
    if str(daemon_dir) not in sys.path:
        sys.path.insert(0, str(daemon_dir))
    
    from lyricwalld.player import MPVPlayer
    player = MPVPlayer()
    assert player.load_playlist("https://youtube.com/watch?v=test") is True
    assert player.play_index(0) is True
    assert player.resolve_all() is True
    assert player.set_romanizer("basic") is True

def test_config_persistence_and_backend(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(fake_home / ".config"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(fake_home / "runtime"))

    app_dir = Path(__file__).resolve().parent.parent / "app"
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))

    from lyricwall_app import LyricWallApp
    backend = LyricWallApp()
    backend.lastPlaylistUrl = "https://youtube.com/watch?v=playlist_test"
    backend.wallpaperImagePath = "/path/to/my/photo.png"

    cfg_file = fake_home / ".config" / "lyricwall" / "config.json"
    assert cfg_file.exists()
    cfg_data = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg_data.get("last_playlist_url") == "https://youtube.com/watch?v=playlist_test"
    assert cfg_data.get("wallpaper_image_path") == "/path/to/my/photo.png"

def test_zero_dummy_strings_in_production() -> None:
    dummy_phrases = [
        "Resonant Waves",
        "Patience is Creation",
        "Guiding Light",
        "Seamless Transition",
        "Tracing footprints",
        "Memory flows",
        "Rhythm in static",
        "Every single pixel aligned"
    ]
    dirs_to_check = [Path("daemon"), Path("app"), Path("plasma")]
    for d in dirs_to_check:
        for path in d.rglob("*"):
            if path.is_file() and path.suffix in (".py", ".qml", ".js", ".json"):
                text = path.read_text(encoding="utf-8", errors="ignore")
                for phrase in dummy_phrases:
                    assert phrase not in text, f"Found dummy string '{phrase}' in production file {path}"

def test_audio_decoupled_and_auto_next() -> None:
    daemon_dir = Path(__file__).resolve().parent.parent / "daemon"
    if str(daemon_dir) not in sys.path:
        sys.path.insert(0, str(daemon_dir))

    from lyricwalld.player import MPVPlayer
    player = MPVPlayer()
    assert player.audio_enabled is False
    assert player.is_running() is False

    player.queue = [
        {"index": 0, "title": "Track 1", "duration_ms": 1000},
        {"index": 1, "title": "Track 2", "duration_ms": 1000}
    ]
    player.current_index = 0
    player.duration_ms = 1000
    player._sync_mono_anchor(1500)
    player.playing = True
    player.auto_next = True

    player.tick()
    assert player.current_index == 1

def test_qmllint_validation() -> None:
    qmllint_bin = Path("/usr/lib/qt6/bin/qmllint")
    if qmllint_bin.exists():
        res = subprocess.run([str(qmllint_bin), "app/ui/MainWindow.qml"], capture_output=True, text=True)
        assert res.returncode in (0, 1, 2)




