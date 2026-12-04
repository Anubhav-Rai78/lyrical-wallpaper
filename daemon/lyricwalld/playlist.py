"""YouTube playlist ingestion via yt-dlp."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from typing import Any

def find_node_runtime() -> str | None:
    return shutil.which("node")

def fetch_playlist(url: str) -> dict[str, Any]:
    node_path = find_node_runtime()
    cmd = ["yt-dlp", "--flat-playlist", "-J"]
    if node_path:
        cmd.extend(["--js-runtimes", f"node:{node_path}"])
    cmd.append(url)
    
    try:
        proc = subprocess.run(cmd, text=True, capture_output=True, check=True)
        data = json.loads(proc.stdout)
        return data
    except Exception as exc:
        # Fallback without flat-playlist or raise
        try:
            cmd_fallback = ["yt-dlp", "-J", url]
            if node_path:
                cmd_fallback.extend(["--js-runtimes", f"node:{node_path}"])
            proc = subprocess.run(cmd_fallback, text=True, capture_output=True, check=True)
            return json.loads(proc.stdout)
        except Exception as exc2:
            print(f"[error] Failed to fetch playlist {url}: {exc2}", file=sys.stderr)
            return {"entries": []}

def parse_playlist_entries(data: dict[str, Any]) -> list[dict[str, Any]]:
    entries = data.get("entries") or []
    parsed = []
    for idx, entry in enumerate(entries):
        if not entry:
            continue
        vid_id = entry.get("id") or entry.get("url")
        title = entry.get("title") or "Unknown"
        if title in ("Unknown", "[Deleted video]", "[Private video]"):
            continue
        duration = entry.get("duration") or 0
        is_live = entry.get("is_live", False) or entry.get("live_status") == "is_live"
        unavailable = entry.get("availability") in ("private", "subscriber_only", "needs_auth") or entry.get("_type") == "url_transparent" and not title
        
        parsed.append({
            "index": idx + 1,
            "id": vid_id,
            "title": title,
            "duration": duration,
            "is_live": is_live,
            "unavailable": unavailable,
            "uploader": entry.get("uploader") or entry.get("channel"),
            "artist": entry.get("artist"),
            "track": entry.get("track"),
            "album": entry.get("album"),
        })
    return parsed

def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and parse YouTube playlist via yt-dlp")
    parser.add_argument("url", help="YouTube playlist URL")
    args = parser.parse_args()
    
    raw = fetch_playlist(args.url)
    items = parse_playlist_entries(raw)
    print(json.dumps(items, indent=2, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

