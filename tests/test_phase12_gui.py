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
