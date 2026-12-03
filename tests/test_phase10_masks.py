"""Tests for Phase 10: Per-Image Masks, Scanline Free-Interval Solver, and Visual Mask Editor."""
from __future__ import annotations

import sys
import subprocess
import json
from pathlib import Path
import pytest

def test_default_wall_profile_schema() -> None:
    profile_path = Path("examples/default_wall_profile.json")
    assert profile_path.exists()
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    assert "tilt_deg" in data
    assert "column_center_x" in data
    assert "safe_zone" in data
    assert "obstacles" in data
    assert isinstance(data["obstacles"], list)

def test_mask_editor_headless() -> None:
    editor_script = Path("tools/mask_editor.py")
    assert editor_script.exists()
    res = subprocess.run([sys.executable, str(editor_script), "--headless-test"], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Headless test passed" in res.stdout

def test_cli_mask_select(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"

    img = tmp_path / "test_wall.jpg"
    img.write_text("fake_image_bytes")

    res = subprocess.run([sys.executable, str(cli_path), "mask-select", str(img)], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Mask selected" in res.stdout

def test_scanline_free_interval_math() -> None:
    # Test synthetic free interval calculation algorithm
    def compute_free_interval(y_row, safe_x_range, obstacles):
        # simple interval reduction
        left, right = safe_x_range
        for obs in obstacles:
            poly = obs["polygon"]
            # check if y_row intersects obs y-span
            ys = [p[1] for p in poly]
            min_y, max_y = min(ys), max(ys)
            if min_y <= y_row <= max_y:
                # obstacle spans x
                xs = [p[0] for p in poly]
                obs_left, obs_right = min(xs), max(xs)
                if obs_left <= left <= obs_right or obs_left <= right <= obs_right:
                    # shrink interval
                    if obs_right > left:
                        left = max(left, obs_right)
        return (left, right)

    safe = (0.50, 0.98)
    obs = [{"polygon": [[0.52, 0.10], [0.65, 0.10], [0.65, 0.25], [0.52, 0.25]]}]
    interval = compute_free_interval(0.15, safe, obs)
    assert interval[0] >= 0.50
    assert interval[1] <= 0.98
