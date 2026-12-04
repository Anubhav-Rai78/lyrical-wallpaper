"""Unit tests for Phase 13 HTTP REST + SSE API & Karalyr provider."""
from __future__ import annotations
import asyncio
import json
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch, MagicMock
from lyricwalld.player import MPVPlayer
from lyricwalld.http_api import LocalHttpApiServer
from lyricwalld.providers.karalyr import KaralyrProvider

def test_karalyr_provider_fallback() -> None:
    provider = KaralyrProvider()
    assert provider.name == "karalyr"
    assert provider.get_lyrics("test") is None

    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.read.return_value = json.dumps([
        {"id": "1", "title": "Test Track", "artist": "Test Artist", "duration": 200, "syncedLyrics": "[00:10.00] Hello", "plainLyrics": "Hello"}
    ]).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        candidates = provider.search("Test Artist", "Test Track")
        assert len(candidates) == 1
        assert candidates[0]["name"] == "Test Track"
        assert candidates[0]["source"] == "karalyr"

        res = provider.fetch("Test Artist", "Test Track", 200.0, "Test Track")
        assert res is not None
        assert res["synced"] is True
        assert len(res["lines"]) == 1

def test_http_api_auth_and_endpoints(tmp_path: Path, monkeypatch) -> None:
    runtime_dir = tmp_path / "runtime"
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime_dir))
    
    player = MPVPlayer()
    token = "test_secret_token_123"
    server = LocalHttpApiServer(player, token, host="127.0.0.1", port=0)

    async def run_test() -> None:
        await server.start()
        port = server.port
        base_url = f"http://127.0.0.1:{port}/v1"

        def do_request(req):
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.read().decode("utf-8")

        # 1. Health check (unauthenticated)
        req = urllib.request.Request(f"{base_url}/health")
        status, body_str = await asyncio.to_thread(do_request, req)
        assert status == 200
        data = json.loads(body_str)
        assert data["status"] == "ok"

        # 2. Status check without auth (should fail 401)
        req_unauth = urllib.request.Request(f"{base_url}/status")
        try:
            await asyncio.to_thread(do_request, req_unauth)
            assert False, "Should have raised HTTPError 401"
        except urllib.error.HTTPError as e:
            assert e.code == 401

        # 3. Status check with auth
        req_auth = urllib.request.Request(f"{base_url}/status", headers={"Authorization": f"Bearer {token}"})
        status, body_str = await asyncio.to_thread(do_request, req_auth)
        assert status == 200
        data = json.loads(body_str)
        assert "status" in data
        assert data["privacy_mode"] is False

        # 4. Privacy mode toggle & redaction check
        req_priv = urllib.request.Request(
            f"{base_url}/privacy",
            data=json.dumps({"enabled": True}).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST"
        )
        status, _ = await asyncio.to_thread(do_request, req_priv)
        assert status == 200

        status, body_str = await asyncio.to_thread(do_request, req_auth)
        data = json.loads(body_str)
        assert data["privacy_mode"] is True
        assert data["status"]["media_title"] == "[Redacted]"

        # 5. Disable privacy
        req_priv_off = urllib.request.Request(
            f"{base_url}/privacy",
            data=json.dumps({"enabled": False}).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST"
        )
        status, _ = await asyncio.to_thread(do_request, req_priv_off)
        assert status == 200

        await server.stop()

    asyncio.run(run_test())
