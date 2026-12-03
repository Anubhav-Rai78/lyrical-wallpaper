"""Tests for Phase 9 Script Toggle (Original/Romanized) and IndicXlit fallback."""
from __future__ import annotations

import asyncio
import os
import subprocess
import json
from pathlib import Path
import pytest

from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer
from lyricwalld.romanize import romanize_text
from lyricwalld.romanize.indic import IndicRomanizer

def test_script_mode_player() -> None:
    player = MPVPlayer()
    assert player.script_mode == "romanized"
    assert player.set_script_mode("original") == "original"
    assert player.toggle_script_mode() == "romanized"

def test_websocket_script_mode_broadcast() -> None:
    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8770)
        await server.start()

        import websockets
        uri = f"ws://127.0.0.1:8770/?token={server.token}"
        async with websockets.connect(uri) as ws:
            # Consume initial snapshot
            await asyncio.wait_for(ws.recv(), timeout=3.0)
            # Send script_mode command
            await ws.send(json.dumps({"action": "script_mode", "mode": "original"}))
            await asyncio.sleep(1.2)
            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            data = json.loads(msg)
            assert data.get("script_mode") == "original"

        await server.stop()

    asyncio.run(run_test())

def test_indic_romanizer_fallback() -> None:
    ind = IndicRomanizer()
    res = ind.romanize("अ")
    assert res == "a"

def test_cli_script_commands(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"

    res = subprocess.run([sys_python := "python3", str(cli_path), "script", "status"], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Script mode" in res.stdout

    res2 = subprocess.run([sys_python, str(cli_path), "script", "original"], capture_output=True, text=True)
    assert res2.returncode == 0
    assert "original" in res2.stdout
