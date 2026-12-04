"""Audit a YouTube playlist for lyrics and safely shift missing tracks to another playlist."""
from __future__ import annotations

import argparse
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from lyricwalld.config import get_config_dir, load_config
from lyricwalld.playlist import fetch_playlist, parse_playlist_entries
from lyricwalld.resolve import resolve_video


def extract_playlist_id(source: str) -> str:
    s = (source or "").strip()
    if "list=" in s:
        qs = parse_qs(urlparse(s).query)
        if qs.get("list"):
            return qs["list"][0]
    m = re.search(r"(PL[A-Za-z0-9_-]+|OLAK5uy_[A-Za-z0-9_-]+)", s)
    return m.group(1) if m else s


def audit_playlist(source: str | None = None, move_to: str | None = None) -> int:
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
        res = resolve_video(entry, force=False, no_cache=False)
        lines = res.get("lines") or []
        is_instrumental_marker = len(lines) == 1 and "♪ Instrumental" in str(lines[0].get("text", ""))

        if res.get("status") != "nothing" and len(lines) >= 2 and not is_instrumental_marker:
            preview = [str(ln.get("text") or "").strip() for ln in lines[:2]]
            ok_tracks.append({"idx": idx, "id": vid, "title": title, "source": res.get("source"), "preview": preview})
            print(f"[{idx:02d}/{len(entries):02d}] OK      | {title} ({res.get('source')})")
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

    if move_to and missing_tracks:
        auth_file = get_config_dir() / "ytmusic_browser.json"
        if not auth_file.exists():
            print(f"\n[move] Missing YouTube Music auth file: {auth_file}")
            print("Run this once (~30s) to authorize shifting tracks between playlists:")
            print(f"  ~/.local/share/lyricwall/venv/bin/ytmusicapi browser --file {auth_file}")
            return 1

        from ytmusicapi import YTMusic

        yt = YTMusic(str(auth_file))
        src_pl_id = extract_playlist_id(playlist_url)

        if move_to.strip().upper() == "NEW":
            dst_pl_id = yt.create_playlist(
                title="LyricWall - Ambient & No-Lyrics",
                description="Tracks moved automatically from LyricWall playlist because they have no synced lyrics.",
                privacy_status="PRIVATE",
            )
            print(f"\n[move] Created destination playlist: https://www.youtube.com/playlist?list={dst_pl_id}")
        else:
            dst_pl_id = extract_playlist_id(move_to)

        missing_ids = [m["id"] for m in missing_tracks if m["id"]]
        # Step 1: Add to destination playlist FIRST so nothing is ever lost
        add_resp = yt.add_playlist_items(dst_pl_id, videoIds=missing_ids, duplicates=False)
        status_str = str(add_resp.get("status", "")) if isinstance(add_resp, dict) else str(add_resp)
        if "SUCCEEDED" not in status_str.upper() and isinstance(add_resp, dict) and "playlistEditResults" not in add_resp:
            print(f"[move] Aborting removal from source playlist because adding to destination returned: {add_resp}")
            return 1
        print(f"[move] Added {len(missing_ids)} track(s) to destination playlist ({dst_pl_id}).")

        # Step 2: Remove from source playlist now that they are safely in destination
        pl_data = yt.get_playlist(src_pl_id, limit=None)
        missing_set = set(missing_ids)
        items_to_remove = [
            t for t in (pl_data.get("tracks") or [])
            if t.get("videoId") in missing_set and t.get("setVideoId")
        ]
        if not items_to_remove:
            print("[move] Tracks copied to destination, but could not remove from source (e.g. 'Liked Music' LM cannot be edited).")
            return 1

        yt.remove_playlist_items(src_pl_id, items_to_remove)
        print(f"[move] Removed {len(items_to_remove)} track(s) from source playlist ({src_pl_id}).")

    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Audit playlist lyrics and optionally move missing tracks to another playlist")
    p.add_argument("url", nargs="?", default="", help="Source playlist URL (defaults to saved playlist)")
    p.add_argument("--move-to", default="", help="Destination playlist URL/ID, or 'NEW' to create a private playlist")
    a = p.parse_args()
    raise SystemExit(audit_playlist(a.url or None, move_to=a.move_to or None))
