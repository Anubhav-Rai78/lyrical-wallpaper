"""Phase 3 daemon core unit tests with mocked/recorded fixtures."""
from __future__ import annotations

import json
from pathlib import Path
from lyricwalld.metadata import clean_title, extract_artist_track
from lyricwalld.validation import fuzzy_match_score, validate_candidate
from lyricwalld.romanize import romanize_text
from lyricwalld.cache import load_cache, save_cache, get_cache_path

def test_clean_title():
    assert clean_title("Aaj Ki Raat (Official Video) | Stree 2") == "Aaj Ki Raat"
    assert clean_title("White Brown Black (Official Music Video)") == "White Brown Black"
    assert clean_title("Song Name [4K]") == "Song Name"

def test_extract_artist_track():
    entry = {"title": "Arijit Singh - Tum Hi Ho (Official Video)", "uploader": "T-Series"}
    artist, track = extract_artist_track(entry)
    assert artist == "Arijit Singh"
    assert track == "Tum Hi Ho"

def test_fuzzy_match_score():
    assert fuzzy_match_score("Aaj Ki Raat", "Aaj Ki Raat") == 100.0
    assert fuzzy_match_score("Aaj Ki Raat", "Something Else") < 50.0

def test_validate_candidate():
    video = {"duration": 180, "title": "Aaj Ki Raat"}
    candidate = {"duration": 179, "name": "Aaj Ki Raat"}
    lines = [{"t": i * 5.0, "text": f"line {i}"} for i in range(10)]
    assert validate_candidate(video, candidate, lines) is True

    # Too short lines count
    assert validate_candidate(video, candidate, lines[:2]) is False

def test_romanize_text():
    # Devanagari text test
    deva = "आज की रात"
    rom = romanize_text(deva)
    assert rom != ""
    # Latin text unchanged
    lat = "Aaj ki raat"
    assert romanize_text(lat) == lat

def test_cache_roundtrip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    vid_id = "test_vid_123"
    record = {
        "video_id": vid_id,
        "status": "synced",
        "source": "lrclib",
        "lines": [{"t": 1.0, "text": "hello"}],
    }
    save_cache(vid_id, record)
    loaded = load_cache(vid_id)
    assert loaded is not None
    assert loaded["status"] == "synced"
    assert loaded["lines"][0]["text"] == "hello"
