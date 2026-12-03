"""Title normalization and artist/track extraction."""
from __future__ import annotations

import re
from typing import Any
from lyricwalld.config import load_overrides

NOISE_PATTERNS = [
    r"(?i)\s*[\(\[].*?(official|music|video|audio|lyric|lyrics|hd|4k|remix|cover|live|visualizer|ft\.?|feat\.?|version|radio|edit|full|song).*?[\)\]]",
    r"(?i)\s*-\s*(official music video|official video|official audio|lyric video|lyrics video|lyrics|audio|visualizer)",
    r"(?i)\s*\|\s*.*$",
    r"(?i)\b(official video|official music video|official audio|lyric video|lyrics video|lyrics|audio|4k video|hd video)\b",
]

def clean_title(title: str) -> str:
    if not title:
        return ""
    cleaned = title
    for pat in NOISE_PATTERNS:
        cleaned = re.sub(pat, "", cleaned)
    # Strip extra whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or title

def extract_artist_track(video_entry: dict[str, Any]) -> tuple[str, str]:
    vid_id = video_entry.get("id") or ""
    overrides = load_overrides()
    if vid_id in overrides:
        ov = overrides[vid_id]
        return ov.get("artist", ""), ov.get("track", "")
    
    artist = video_entry.get("artist")
    track = video_entry.get("track")
    if artist and track:
        return artist.strip(), track.strip()
    
    title = video_entry.get("title") or ""
    uploader = video_entry.get("uploader") or ""
    
    # Try splitting by hyphen if present: "Artist - Track"
    if " - " in title:
        parts = title.split(" - ", 1)
        potential_artist = parts[0].strip()
        potential_track = clean_title(parts[1])
        # If uploader matches artist or artist is clean
        return potential_artist, potential_track
    
    cleaned = clean_title(title)
    if " by " in cleaned.lower():
        parts = re.split(r"(?i)\s+by\s+", cleaned, 1)
        return parts[1].strip(), parts[0].strip()
    
    return uploader, cleaned

