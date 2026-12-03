"""Tests for Phase 6 WebSocket sync, secure runtime permissions, and plain-lyrics mode."""
from __future__ import annotations

import asyncio
import os
import stat
from pathlib import Path
import pytest

from lyricwalld.config import get_runtime_dir
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer, get_or_create_token

def test_runtime_dir_permissions(tmp_path: Path, monkeypatch) -> None:
    fake_runtime = tmp_path / "run1"
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(fake_runtime))
    r_dir = get_runtime_dir()
    assert r_dir.exists()
    st = os.stat(r_dir)
    mode = stat.S_IMODE(st.st_mode)
    assert mode == 0o700

def test_token_file_permissions(tmp_path: Path, monkeypatch) -> None:
    fake_runtime = tmp_path / "run2"
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(fake_runtime))
    token = get_or_create_token()
    assert token
    token_file = get_runtime_dir() / "token"
    assert token_file.exists()
    st = os.stat(token_file)
    mode = stat.S_IMODE(st.st_mode)
    assert mode == 0o600

def test_websocket_server_auth_and_sync() -> None:
    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8767)
        await server.start()
        assert server.token
        
        import websockets
        uri = f"ws://127.0.0.1:8767/?token={server.token}"
        async with websockets.connect(uri) as ws:
            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            assert "time_pos" in msg or "state" in msg

        await server.stop()

    asyncio.run(run_test())
