"""Cache-first lyric resolver with multi-provider fallbacks and validation."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Any
from lyricwalld.config import load_config
from lyricwalld.cache import load_cache, save_cache
from lyricwalld.metadata import extract_artist_track, clean_title
from lyricwalld.validation import validate_candidate
from lyricwalld.providers.lrclib import LRCLIBProvider
from lyricwalld.providers.karalyr import KaralyrProvider
from lyricwalld.providers.syncedlyrics_provider import SyncedLyricsProvider
from lyricwalld.providers.ytcaptions import YTCaptionsProvider
from lyricwalld.romanize import romanize_text

logger = logging.getLogger("lyricwalld.resolve")

def resolve_video(video_entry: dict[str, Any], force: bool = False, no_cache: bool = False) -> dict[str, Any]:
    vid_id = video_entry.get("id") or ""
    if not vid_id:
        vid_id = video_entry.get("title", "unknown")

    # 1. Check cache first (unless force or no_cache)
    config = load_config()
    ttl = config.get("negative_ttl_hours", 24)
    if not no_cache:
        cached = load_cache(vid_id, ttl_hours=ttl, force=force)
        if cached:
            return cached

    artist, track = extract_artist_track(video_entry)
    duration = video_entry.get("duration") or 0
    title = video_entry.get("title") or ""
    video_url = f"https://www.youtube.com/watch?v={vid_id}" if not vid_id.startswith("http") else vid_id

    providers = [
        LRCLIBProvider(timeout=config.get("timeout_seconds", 4), delay=config.get("polite_delay_seconds", 1.0)),
        KaralyrProvider(),
        SyncedLyricsProvider(timeout=config.get("timeout_seconds", 4), delay=config.get("polite_delay_seconds", 1.0)),
        YTCaptionsProvider(),
    ]

    result_record = {
        "video_id": vid_id,
        "title": title,
        "artist": artist,
        "track": track,
        "status": "nothing",
        "source": None,
        "synced": False,
        "lines": [],
        "network_error": False,
    }

    has_network_error = False

    # Try providers in configured order
    for prov in providers:
        res = None
        try:
            if isinstance(prov, YTCaptionsProvider):
                res = prov.fetch_video(video_url, title=title)
            else:
                res = prov.fetch(artist, track, duration, title)
        except Exception as exc:
            logger.error("Provider %s error for video %s: %s", prov.name, vid_id, exc)
            has_network_error = True

        if res:
            lines = res.get("lines", [])
            candidate = res.get("candidate", {})
            synced = res.get("synced", False)

            # Validate candidate
            if validate_candidate(video_entry, candidate, lines):
                original_lines = []
                romanized_lines = []
                for l in lines:
                    txt = l.get("text", "")
                    rom = romanize_text(txt) if txt != romanize_text(txt) else ""
                    original_lines.append({
                        "t": l.get("t", 0.0),
                        "text": txt,
                    })
                    romanized_lines.append({
                        "t": l.get("t", 0.0),
                        "text": rom if rom else txt,
                    })

                status = "synced" if synced else "plain"
                result_record.update({
                    "status": status,
                    "source": res.get("source"),
                    "synced": synced,
                    "original_lines": original_lines,
                    "romanized_lines": romanized_lines,
                    "lines": romanized_lines,
                    "network_error": False,
                })
                if not no_cache:
                    save_cache(vid_id, result_record)
                return result_record

    result_record["network_error"] = has_network_error
    if not no_cache:
        save_cache(vid_id, result_record)
    return result_record

def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve lyrics for a video entry")
    parser.add_argument("video_id", help="YouTube video ID or URL")
    parser.add_argument("--title", default="", help="Video title")
    parser.add_argument("--duration", type=float, default=0.0, help="Video duration in seconds")
    parser.add_argument("--force", action="store_true", help="Bypass cache")
    parser.add_argument("--no-cache", action="store_true", help="Do not read or write cache")
    args = parser.parse_args()

    entry = {"id": args.video_id, "title": args.title, "duration": args.duration}
    res = resolve_video(entry, force=args.force, no_cache=args.no_cache)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

