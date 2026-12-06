"""Tests for Phase 14 hardening: wallpaper image upload pipeline with path normalization & Pillow validation, and MPVPlayer circuit breaker."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import pytest
from PIL import Image

from lyricwalld.config import get_runtime_dir, get_cache_dir
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer


def test_wallpaper_image_pipeline_and_circuit_breaker(tmp_path: Path, monkeypatch) -> None:
    fake_cache = tmp_path / "cache"
    fake_runtime = tmp_path / "runtime"
    monkeypatch.setenv("XDG_CACHE_HOME", str(fake_cache))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(fake_runtime))

    # Create a valid test image
    valid_img_path = tmp_path / "my test wallpaper.png"
    img = Image.new("RGB", (100, 100), color="red")
    img.save(valid_img_path)

    # Create an invalid non-image file
    invalid_file_path = tmp_path / "not_an_image.txt"
    invalid_file_path.write_text("hello world", encoding="utf-8")

    async def run_test() -> None:
        player = MPVPlayer()
        server = WebSocketSnapshotServer(player=player, host="127.0.0.1", port=0)
        await server.start()

        api = server.http_api

        # Test 1: POST valid image with space in file:// URL path to /v1/wallpaper/image via route
        file_url = f"file://{tmp_path}/my%20test%20wallpaper.png"
        body_data = json.dumps({"path": file_url}).encode("utf-8")
        resp_data, status_code, is_sse = await api.route("POST", "/v1/wallpaper/image", body_data)
        assert status_code == 200
        assert resp_data.get("success") is True
        assert "center_clean.png" in resp_data.get("path")
        assert resp_data.get("image_rev") > 1

        # Test 2: POST valid image to /v1/wallpaper/privacy-image via route
        body_priv = json.dumps({"path": str(valid_img_path)}).encode("utf-8")
        resp_data, status_code, is_sse = await api.route("POST", "/v1/wallpaper/privacy-image", body_priv)
        assert status_code == 200
        assert resp_data.get("success") is True
        assert "privacy_gate.jpg" in resp_data.get("path")

        # Test 3: POST invalid non-image file -> should return 400
        body_bad = json.dumps({"path": str(invalid_file_path)}).encode("utf-8")
        resp_data, status_code, is_sse = await api.route("POST", "/v1/wallpaper/image", body_bad)
        assert status_code == 400
        assert "error" in resp_data

        # Test 4: MPVPlayer Circuit Breaker test
        player.queue = [
            {"id": "t1", "title": "Track 1", "url": "invalid://url1"},
            {"id": "t2", "title": "Track 2", "url": "invalid://url2"},
            {"id": "t3", "title": "Track 3", "url": "invalid://url3"},
        ]
        player.audio_enabled = True
        player.consecutive_track_failures = 0
        player._activate_track(0)
        player.consecutive_track_failures = 3
        ok = player._activate_track(1)
        assert ok is False
        assert player.playing is False
        assert player.paused is True
        assert "Circuit breaker tripped" in player.last_error

        await server.stop()

    asyncio.run(run_test())

