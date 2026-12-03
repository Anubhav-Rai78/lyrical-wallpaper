"""Tests for Phase 4 player and WebSocket snapshot server."""
from __future__ import annotations

import asyncio
import pytest
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer, get_or_create_token

def test_token_generation() -> None:
    token = get_or_create_token()
    assert token
    assert isinstance(token, str)
    assert len(token) >= 16

def test_player_lifecycle() -> None:
    player = MPVPlayer()
    ok = player.start_daemon()
    assert ok or not player.is_running()
    if player.is_running():
        st = player.get_status()
        assert "state" in st
        assert player.stop()

def test_websocket_server() -> None:
    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=8766)
        await server.start()
        assert server.token
        await server.stop()

    asyncio.run(run_test())

