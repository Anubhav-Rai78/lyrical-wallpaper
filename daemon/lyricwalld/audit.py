"""Audit a YouTube playlist for real lyrics and optionally prune tracks without lyrics."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from lyricwalld.config import get_config_dir, load_config
from lyricwalld.playlist import fetch_playlist, parse_playlist_entries
from lyricwalld.providers.lrclib import LRCLIBProvider
from lyricwalld.providers.shazam_fingerprint import ShazamFingerprintProvider
from lyricwalld.providers.syncedlyrics_provider import SyncedLyricsProvider
from lyricwalld.providers.yt_transcript_api import YTTranscriptAPIProvider
from lyricwalld.providers.ytcaptions import YTCaptionsProvider
from lyricwalld.providers.ytmusic import YTMusicProvider
from lyricwalld.romanize import romanize_text
from lyricwalld.validation import validate_candidate


def extract_playlist_id(source: str) -> str:
    s = (source or "").strip()
    if "list=" in s:
        qs = parse_qs(urlparse(s).query)
        if qs.get("list"):
            return qs["list"][0]
    m = re.search(r"(PL[A-Za-z0-9_-]+|OLAK5uy_[A-Za-z0-9_-]+)", s)
    return m.group(1) if m else s


def quick_check_track(entry: dict[str, Any], timeout: int = 6) -> tuple[bool, str, list[str]]:
    """Fast check (YTMusic ID -> Captions -> Shazam) returning (has_lyrics, source, preview_lines)."""
    vid_id = entry.get("id") or ""
    title = entry.get("title") or ""
    duration = entry.get("duration") or 0
    video_url = entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}"

    lrc_subs = [
        LRCLIBProvider(timeout=timeout, delay=0.25),
        SyncedLyricsProvider(timeout=timeout, delay=0.25),
    ]
    providers = [
        YTMusicProvider(),
        YTTranscriptAPIProvider(),
        YTCaptionsProvider(),
        ShazamFingerprintProvider(),
    ]

    for prov in providers:
        res = None
        try:
            if isinstance(prov, YTMusicProvider):
                res = prov.fetch_by_video_id(video_url, duration, lrc_subs)
            elif isinstance(prov, ShazamFingerprintProvider):
                res = prov.identify_and_fetch(video_url, duration, lrc_subs)
            else:
                res = prov.fetch_video(video_url, title=title)
        except Exception:
            continue

        if not res:
            continue

        lines = res.get("lines") or []
        cand = res.get("candidate") or {}
        if len(lines) >= 3 and validate_candidate(entry, cand, lines):
            preview = []
            for ln in lines[:2]:
                txt = str(ln.get("text") or "").strip()
                rom = romanize_text(txt)
                preview.append(rom if rom else txt)
            return True, str(res.get("source") or prov.name), preview

    return False, "none", []


def audit_playlist(source: str | None = None, prune: bool = False) -> int:
    cfg = load_config()
    playlist_url = (source or cfg.get("last_playlist_url") or "").strip()
    if not playlist_url:
        print("[error] No playlist URL provided or saved in ~/.config/lyricwall/config.json")
        return 1

    print(f"Fetching playlist entries from: {playlist_url}\n")
    raw = fetch_playlist(playlist_url)
    entries = parse_playlist_entries(raw)
    if not entries:
        print("[error] Could not fetch any entries from playlist.")
        return 1

    ok_tracks: list[dict[str, Any]] = []
    missing_tracks: list[dict[str, Any]] = []

    for idx, entry in enumerate(entries, start=1):
        vid = entry.get("id") or ""
        title = entry.get("title") or "Unknown"
        has_lyrics, src, preview = quick_check_track(entry, timeout=cfg.get("timeout_seconds", 6))
        if has_lyrics:
            ok_tracks.append({"idx": idx, "id": vid, "title": title, "source": src, "preview": preview})
            print(f"[{idx:02d}/{len(entries):02d}] OK      | {title} ({src})")
            print(f"            -> {' / '.join(preview)}")
        else:
            missing_tracks.append({"idx": idx, "id": vid, "title": title})
            print(f"[{idx:02d}/{len(entries):02d}] MISSING | {title} [https://youtu.be/{vid}]")

    print("\n" + "=" * 72)
    print(f"SUMMARY: {len(ok_tracks)} with lyrics | {len(missing_tracks)} without lyrics (out of {len(entries)})")
    print("=" * 72)
    if missing_tracks:
        print("\nTracks WITHOUT lyrics:")
        for m in missing_tracks:
            print(f"  - [{m['idx']:02d}] {m['title']} (id: {m['id']})")

    if prune and missing_tracks:
        auth_file = get_config_dir() / "ytmusic_browser.json"
        if not auth_file.exists():
            print(f"\n[prune] Missing auth file: {auth_file}")
            print("Run this once to authorize playlist editing:")
            print(f"  ~/.local/share/lyricwall/venv/bin/ytmusicapi browser --file {auth_file}")
            return 1

        from ytmusicapi import YTMusic

        pl_id = extract_playlist_id(playlist_url)
        yt = YTMusic(str(auth_file))
        pl_data = yt.get_playlist(pl_id, limit=None)
        missing_ids = {m["id"] for m in missing_tracks if m["id"]}
        items_to_remove = [
            t for t in (pl_data.get("tracks") or [])
            if t.get("videoId") in missing_ids and t.get("setVideoId")
        ]
        if not items_to_remove:
            print("\n[prune] No removable tracks matched (note: YouTube blocks API removal from 'Liked Music' LM).")
            return 1

        yt.remove_playlist_items(pl_id, items_to_remove)
        print(f"\n[prune] Removed {len(items_to_remove)} track(s) from YouTube playlist {pl_id}.")

    return 0


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Audit playlist lyrics")
    p.add_argument("url", nargs="?", default="", help="Playlist URL")
    p.add_argument("--prune", action="store_true", help="Remove missing tracks from YouTube playlist")
    a = p.parse_args()
    raise SystemExit(audit_playlist(a.url or None, prune=a.prune))
