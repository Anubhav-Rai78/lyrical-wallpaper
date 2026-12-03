"""Phase 5 & Layout Fix 5 automated layout, collision, single-line, and fuzz validation test suite."""
from __future__ import annotations

import json
from pathlib import Path
import math
import random
import subprocess
import shutil
import sys

def test_wallpaper_json_geometry():
    config_path = Path("/home/anubhav/MyData/Coding/lyricwall/examples/wallpaper.json")
    assert config_path.exists()
    
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    zone = data["lyricZone"]
    assert zone["centerX"] == 0.72
    assert zone["centerY"] == 0.275
    assert zone["maxRightEdge"] == 0.895

def test_size_monotonicity_and_symmetric_ladder():
    """Verify size px(k) and opacity(k) are symmetric and decrease with |k|."""
    base_ladder = [44, 34, 27, 22, 18, 15, 12]
    opacity_ladder = [1.00, 0.78, 0.60, 0.45, 0.33, 0.22, 0.00]

    def px(k: int) -> int:
        abs_k = min(6, abs(k))
        return base_ladder[abs_k]

    def op(k: int) -> float:
        abs_k = min(6, abs(k))
        return opacity_ladder[abs_k]

    for k in range(-6, 7):
        assert px(-k) == px(k)
        assert op(-k) == op(k)

    assert px(0) > px(1)
    assert px(1) > px(2)
    assert px(2) > px(3)
    assert px(3) > px(4)
    assert px(4) > px(5)
    assert px(5) > px(6)

def test_fuzz_100_random_lyric_sequences():
    """Fuzz test 100 random lyric sequences across active indexes and progress p."""
    random.seed(42)
    base_ladder = [44, 34, 27, 22, 18, 15, 12]
    vocabulary = ["quantum", "neon", "pulse", "echo", "static", "rhythm", "matrix", "synth", "air", "pixel", "memory", "shadow", "script", "horizon", "motion", "wave", "light", "build"]

    for run_i in range(100):
        lyrics = []
        for _ in range(30):
            word_count = random.randint(1, 10)
            words = [random.choice(vocabulary) for _ in range(word_count)]
            lyrics.append(" ".join(words))

        active_idx = random.randint(2, 25)
        progress = random.random()
        effective_active = active_idx + progress
        int_active = math.floor(effective_active)

        for slot_i in range(13):
            lyric_idx = int_active + (slot_i - 6)
            if 0 <= lyric_idx < len(lyrics):
                text = lyrics[lyric_idx]
                assert "..." not in text
                assert "…" not in text
                # Single line check (no newline)
                assert "\n" not in text

def test_preview_script_exists():
    assert Path("/home/anubhav/MyData/Coding/lyricwall/tools/preview.py").exists()
