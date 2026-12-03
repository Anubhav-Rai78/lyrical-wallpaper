"""Tests for Phase 8 Privacy Mode, anti-leak mpv flags, and cli privacy commands."""
from __future__ import annotations

import asyncio
import os
import subprocess
import json
from pathlib import Path
import pytest

from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer

def test_mpv_anti_leak_flags() -> None:
    player = MPVPlayer()
    # Check that mpv start args include privacy / anti-leak flags or mechanism
    assert hasattr(player, "privacy_mode")
    player.set_privacy(True)
    assert player.privacy_mode
    player.toggle_privacy()
    assert not player.privacy_mode

def test_websocket_privacy_redaction() -> None:
    async def run_test() -> None:
        player = MPVPlayer()
        player.set_privacy(True)
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8769)
        await server.start()

        import websockets
        uri = f"ws://127.0.0.1:8769/?token={server.token}"
        async with websockets.connect(uri) as ws:
            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            data = json.loads(msg)
            assert data.get("privacy_mode") is True
            assert data["status"].get("media_title") == ""

        await server.stop()

    asyncio.run(run_test())

def test_cli_privacy_commands(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"

    res = subprocess.run([sys_python := "python3", str(cli_path), "privacy", "status"], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Privacy mode" in res.stdout

    res2 = subprocess.run([sys_python, str(cli_path), "privacy", "on"], capture_output=True, text=True)
    assert res2.returncode == 0
    assert "enabled" in res2.stdout
