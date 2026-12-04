"""Title normalization and artist/track extraction."""
from __future__ import annotations

import re
from typing import Any
from lyricwalld.config import load_overrides

PREFIX_NOISE = [
    r"(?i)^(full\s+video\s+song|video\s+song|full\s+song|official\s+video|official\s+music\s+video|lyrical\s+video|lyrical|audio\s+song)\s*[:\-|]\s*",
]

NOISE_PATTERNS = [
    r"(?i)\s*[\(\[].*?(official|music|video|audio|lyric|lyrics|hd|4k|remix|cover|live|visualizer|ft\.?|feat\.?|version|radio|edit|full|song|theme|from).*?[\)\]]",
    r"(?i)\s*-\s*(official music video|official video|official audio|lyric video|lyrics video|lyrics|audio|visualizer|full video song|video song).*$",
    r"(?i)\b(official video|official music video|official audio|lyric video|lyrics video|4k video|hd video|full video song|video song)\b",
]

GENERIC_SEGMENTS = {
    "official video", "official music video", "full video song", "video song",
    "lyrical", "lyrics", "audio", "edit", "status", "whatsapp status", "4k", "hd",
}


def clean_title(title: str) -> str:
    if not title:
        return ""
    cleaned = title.strip()
    for pat in PREFIX_NOISE:
        cleaned = re.sub(pat, "", cleaned).strip()

    if "|" in cleaned:
        segments = [s.strip() for s in cleaned.split("|") if s.strip()]
        useful = [s for s in segments if s.lower() not in GENERIC_SEGMENTS and len(s) > 2]
        if useful:
            if len(useful[0].split()) == 1 and len(useful) > 1 and useful[0].lower() in {"love", "sad", "theme", "song", "music"}:
                cleaned = f"{useful[1]} {useful[0]}"
            else:
                cleaned = useful[0]

    for pat in NOISE_PATTERNS:
        cleaned = re.sub(pat, "", cleaned)

    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -|:")
    return cleaned or title


def build_search_queries(artist: str, track: str, title: str) -> list[str]:
    """Generate ranked search queries from specific to broad; never fails on arbitrary titles."""
    queries: list[str] = []
    c_title = clean_title(title)
    c_track = clean_title(track)

    pipe_combo = ""
    if "|" in title:
        segs = [s.strip() for s in title.split("|") if s.strip() and s.strip().lower() not in GENERIC_SEGMENTS]
        for idx, s in enumerate(segs):
            for pat in PREFIX_NOISE:
                s = re.sub(pat, "", s).strip()
            segs[idx] = s
        if len(segs) >= 2:
            pipe_combo = f"{segs[0]} {segs[1]}".strip()

    for q in (
        pipe_combo if (pipe_combo and len(c_title.split()) == 1) else "",
        f"{artist} {c_track}".strip() if (artist and c_track and len(c_title.split()) > 1) else "",
        c_title if len(c_title.split()) > 1 else "",
        pipe_combo,
        f"{artist} {c_track}".strip() if artist and c_track else "",
        c_title,
        c_track,
    ):
        q_norm = re.sub(r"\s+", " ", q).strip()
        if q_norm and len(q_norm) >= 2 and q_norm not in queries:
            queries.append(q_norm)
    return queries


def extract_artist_track(video_entry: dict[str, Any]) -> tuple[str, str]:
    vid_id = video_entry.get("id") or ""
    overrides = load_overrides()
    if vid_id in overrides:
        ov = overrides[vid_id]
        return ov.get("artist", ""), ov.get("track", "")

    artist = video_entry.get("artist")
    track = video_entry.get("track")
    if artist and track:
        return artist.strip(), clean_title(track)

    title = video_entry.get("title") or ""
    uploader = video_entry.get("uploader") or ""

    if " - " in title:
        parts = title.split(" - ", 1)
        return clean_title(parts[0]), clean_title(parts[1])

    cleaned = clean_title(title)
    if " by " in cleaned.lower():
        parts = re.split(r"(?i)\s+by\s+", cleaned, 1)
        return parts[1].strip(), parts[0].strip()

    return uploader, cleaned
