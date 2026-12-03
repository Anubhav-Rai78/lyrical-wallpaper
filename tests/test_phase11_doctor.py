"""Tests for Phase 11: lyricwallctl doctor, demo generator, and CI integration."""
from __future__ import annotations

import sys
import subprocess
from pathlib import Path
import pytest

def test_lyricwallctl_doctor(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"

    res = subprocess.run([sys.executable, str(cli_path), "doctor"], capture_output=True, text=True)
    # Doctor might return 0 or 1 depending on whether optional binaries like mpv/kpackagetool6 are installed,
    # but it should output diagnostics and not crash.
    assert "Running LyricWall Doctor diagnostics..." in res.stdout
    assert "Doctor check complete:" in res.stdout

def test_generate_demo_preview() -> None:
    demo_script = Path(__file__).resolve().parent.parent / "examples" / "generate_demo_preview.py"
    assert demo_script.exists()
    res = subprocess.run([sys.executable, str(demo_script)], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Demo" in res.stdout
    assert Path("/tmp/lyricwall_demo.png").exists()
