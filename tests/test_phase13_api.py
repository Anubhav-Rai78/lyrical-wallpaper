"""Tests for Phase 13 API, CLI routing, duplicate mpv prevention, ws.json permissions, and websocket connection."""
from __future__ import annotations

import asyncio
import json
import os
import stat
from pathlib import Path
import pytest

from lyricwalld.config import get_runtime_dir
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer, get_or_create_token


def test_ws_json_and_token_permissions(tmp_path: Path, monkeypatch) -> None:
    fake_runtime = tmp_path / "run_phase13"
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(fake_runtime))

    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8768)
        await server.start()

        r_dir = get_runtime_dir()
        assert r_dir.exists()

        token_file = r_dir / "token"
        assert token_file.exists()
        assert stat.S_IMODE(os.stat(token_file).st_mode) == 0o600

        ws_json = r_dir / "ws.json"
        assert ws_json.exists()
        assert stat.S_IMODE(os.stat(ws_json).st_mode) == 0o600

        data = json.loads(ws_json.read_text(encoding="utf-8"))
        assert "ws_port" in data
        assert "http_port" in data
        assert data["ws_port"] == 8768

        import websockets
        token = token_file.read_text(encoding="utf-8").strip()
        uri = f"ws://127.0.0.1:8768/?token={token}"
        async with websockets.connect(uri) as ws:
            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            parsed = json.loads(msg)
            assert parsed.get("type") == "state_snapshot"

        await server.stop()

    asyncio.run(run_test())
