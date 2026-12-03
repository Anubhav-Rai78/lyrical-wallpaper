"""Tests for Phase 7 Controls plasmoid, WebSocket control commands, and kpackage install/uninstall."""
from __future__ import annotations

import asyncio
import os
import subprocess
import json
from pathlib import Path
import pytest

from lyricwalld.config import get_runtime_dir
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer, get_or_create_token

def test_websocket_control_commands() -> None:
    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8768)
        await server.start()
        assert server.token

        import websockets
        uri = f"ws://127.0.0.1:8768/?token={server.token}"
        async with websockets.connect(uri) as ws:
            # Send toggle/pause/seek/next/prev commands
            await ws.send(json.dumps({"action": "toggle"}))
            await ws.send(json.dumps({"action": "next"}))
            await ws.send(json.dumps({"action": "prev"}))
            await ws.send(json.dumps({"action": "seek", "position_ms": 15000}))
            await ws.send(json.dumps({"action": "privacy", "privacy": True}))

            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            assert "time_pos" in msg or "state" in msg

        await server.stop()

    asyncio.run(run_test())

def test_isolated_kpackage_controls(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(fake_home),
        "XDG_SESSION_TYPE": "wayland",
    }
    repo_root = Path(__file__).resolve().parent.parent
    # Run install.sh with --components controls
    subprocess.run(
        [str(repo_root / "install.sh"), "--yes", "--skip-deno", "--components", "controls"],
        env=env,
        text=True,
        check=True,
    )
    manifest_path = fake_home / ".local" / "share" / "lyricwall" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert any(k["id"] == "com.lyricwall.controls" for k in manifest["kpackages"])

    # Run uninstall
    subprocess.run(
        [str(fake_home / ".local" / "bin" / "lyricwallctl"), "uninstall", "--purge"],
        env=env,
        text=True,
        check=True,
    )
    assert not manifest_path.exists()
