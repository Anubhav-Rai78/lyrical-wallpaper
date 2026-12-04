"""Combined link-first & cleaned-metadata resolver: YTMusic ID -> Captions -> Clean LRC -> Shazam -> Whisper ASR."""
from __future__ import annotations

import argparse
import json
import logging
from typing import Any
from lyricwalld.config import load_config
from lyricwalld.cache import load_cache, save_cache
from lyricwalld.metadata import extract_artist_track
from lyricwalld.validation import validate_candidate
from lyricwalld.providers.lrclib import LRCLIBProvider
from lyricwalld.providers.syncedlyrics_provider import SyncedLyricsProvider
from lyricwalld.providers.ytmusic import YTMusicProvider
from lyricwalld.providers.yt_transcript_api import YTTranscriptAPIProvider
from lyricwalld.providers.ytcaptions import YTCaptionsProvider
from lyricwalld.providers.shazam_fingerprint import ShazamFingerprintProvider
from lyricwalld.providers.whisper_asr import WhisperASRProvider
from lyricwalld.romanize import romanize_text

logger = logging.getLogger("lyricwalld.resolve")


def _try_clean_metadata_lrc(
    artist: str,
    track: str,
    duration: float,
    title: str,
    lrc_providers: list[Any],
) -> dict[str, Any] | None:
    """Query LRCLIB/SyncedLyrics with cleaned artist+track and Ft. artist extraction."""
    import re
    generic_uploaders = {
        "youtube", "t-series", "zee music company", "saregama music",
        "tips official", "sony music india", "yrf", "geet mp3", "desi melodies",
    }
    clean_art = "" if artist.strip().lower() in generic_uploaders else artist.strip()
    clean_trk = track.strip()

    # Extract featured artist from titles like "Sahiba | Ve Mirziya | Ft. Simran Kaur dhadli | ..."
    ft_match = re.search(r"(?:ft\.?|feat\.?)\s+([^|\-\(\)]+)", title, flags=re.IGNORECASE)
    ft_artist = ft_match.group(1).strip() if ft_match else ""
    first_pipe = re.split(r"[|\-\(\)]", title)[0].strip() if title else ""

    pairs: list[tuple[str, str]] = []
    if clean_trk and (clean_art or len(clean_trk.split()) >= 2):
        pairs.append((clean_art, clean_trk))
    if ft_artist and first_pipe:
        pairs.append((ft_artist, first_pipe))

    for art_q, trk_q in pairs:
        for prov in lrc_providers:
            res = prov.fetch(art_q, trk_q, duration, f"{art_q} - {trk_q}" if art_q else trk_q)
            if res and res.get("lines"):
                return res
    return None


def resolve_video(video_entry: dict[str, Any], force: bool = False, no_cache: bool = False) -> dict[str, Any]:
    vid_id = video_entry.get("id") or ""
    if not vid_id:
        vid_id = video_entry.get("title", "unknown")

    config = load_config()
    ttl = config.get("negative_ttl_hours", 24)
    if not no_cache:
        cached = load_cache(vid_id, ttl_hours=ttl, force=force)
        if cached and cached.get("status") != "nothing":
            return cached

    artist, track = extract_artist_track(video_entry)
    duration = video_entry.get("duration") or 0
    title = video_entry.get("title") or ""
    video_url = video_entry.get("url") or (
        f"https://www.youtube.com/watch?v={vid_id}" if not str(vid_id).startswith("http") else vid_id
    )

    lrc_sub_providers = [
        LRCLIBProvider(timeout=config.get("timeout_seconds", 6), delay=0.30),
        SyncedLyricsProvider(timeout=config.get("timeout_seconds", 6), delay=0.30),
    ]

    steps = [
        ("ytmusic", YTMusicProvider()),
        ("yt_transcript_api", YTTranscriptAPIProvider()),
        ("ytcaptions", YTCaptionsProvider()),
        ("clean_lrc", None),
        ("shazam_fingerprint", ShazamFingerprintProvider()),
        ("whisper_asr", WhisperASRProvider()),
    ]

    result_record: dict[str, Any] = {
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

    for step_name, prov in steps:
        res = None
        try:
            if step_name == "ytmusic":
                res = prov.fetch_by_video_id(video_url, duration, lrc_sub_providers)
            elif step_name == "clean_lrc":
                res = _try_clean_metadata_lrc(artist, track, duration, title, lrc_sub_providers)
            elif step_name == "shazam_fingerprint":
                res = prov.identify_and_fetch(video_url, duration, lrc_sub_providers)
            else:
                res = prov.fetch_video(video_url, title=title)
        except Exception as exc:
            logger.error("Provider %s error for video %s: %s", step_name, vid_id, exc)
            has_network_error = True

        if res:
            lines = res.get("lines", [])
            candidate = res.get("candidate", {})
            synced = res.get("synced", False)

            if validate_candidate(video_entry, candidate, lines):
                original_lines = []
                romanized_lines = []
                for ln in lines:
                    txt = ln.get("text", "")
                    rom = romanize_text(txt)
                    original_lines.append({"t": ln.get("t", 0.0), "text": txt})
                    romanized_lines.append({"t": ln.get("t", 0.0), "text": rom if rom else txt})

                if not synced and len(romanized_lines) > 1:
                    total_sec = max(float(duration or 180.0) - 10.0, len(romanized_lines) * 2.5)
                    step = total_sec / len(romanized_lines)
                    for idx_ln in range(len(romanized_lines)):
                        t_est = round(4.0 + idx_ln * step, 2)
                        original_lines[idx_ln]["t"] = t_est
                        romanized_lines[idx_ln]["t"] = t_est
                    synced = True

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
