"""Lyric candidate validation gates from FEASIBILITY.md."""
from __future__ import annotations

import difflib
import re
from typing import Any
from lyricwalld.metadata import clean_title

VERSION_MARKERS = {
    "live", "cover", "remix", "slowed", "sped up", "8d", "nightcore", "reverb", "lofi", "karaoke", "instrumental"
}

def extract_version_markers(text: str) -> set[str]:
    found = set()
    lower = text.lower()
    for m in VERSION_MARKERS:
        if re.search(rf"\b{m}\b", lower):
            found.add(m)
    return found

def fuzzy_match_score(query: str, candidate: str) -> float:
    if not query or not candidate:
        return 0.0
    return difflib.SequenceMatcher(None, query.lower(), candidate.lower()).ratio() * 100.0

def validate_candidate(video_entry: dict[str, Any], candidate: dict[str, Any], lyrics_lines: list[dict[str, Any]]) -> bool:
    vid_duration = video_entry.get("duration") or 0
    cand_duration = candidate.get("duration") or 0
    
    v_title = video_entry.get("title") or ""
    c_title = candidate.get("name") or candidate.get("trackName") or ""
    
    score_track = fuzzy_match_score(v_title, c_title)
    uploader = video_entry.get("uploader") or ""
    score_with_artist = fuzzy_match_score(f"{uploader} {v_title}", c_title)
    best_score = max(score_track, score_with_artist)
    
    artist, track = video_entry.get("artist") or "", video_entry.get("track") or ""
    c_artist = candidate.get("artistName") or ""
    if artist and track:
        score_art_track = fuzzy_match_score(f"{artist} {track}", f"{c_artist} {c_title}")
        best_score = max(best_score, score_art_track)

    cleaned_v = clean_title(v_title)
    if cleaned_v:
        best_score = max(best_score, fuzzy_match_score(cleaned_v, c_title))

    is_yt_captions = candidate.get("source") == "ytcaptions" or bool(candidate.get("vtt"))
    if not is_yt_captions and best_score < 70.0:
        return False
        
    # 1. Duration check: max(12s, 8% of video duration), relaxed if title match is high
    if vid_duration > 0 and cand_duration > 0:
        tolerance = 60.0 if best_score >= 80.0 else max(12.0, vid_duration * 0.08)
        if abs(vid_duration - cand_duration) > tolerance:
            return False
            
    # 2. Version marker check
    v_markers = extract_version_markers(v_title)
    c_markers = extract_version_markers(c_title)
    if v_markers != c_markers:
        return False

    # 3. Synchronized text requirements: at least 4 nonempty timed lines, monotonic timestamps, final timestamp <= duration + 60s
    if lyrics_lines:
        valid_lines = [l for l in lyrics_lines if l.get("text", "").strip()]
        if len(valid_lines) < 4:
            return False
            
        last_t = -1.0
        for l in valid_lines:
            t = l.get("t", -1.0)
            if t < 0 or t < last_t:
                return False
            last_t = t
            
        if vid_duration > 0 and last_t > (vid_duration + 60.0):
            return False

    return True
