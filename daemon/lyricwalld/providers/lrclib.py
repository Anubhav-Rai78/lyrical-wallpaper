"""LRCLIB lyrics provider."""
from __future__ import annotations

import logging
import re
import time
import requests
from typing import Any
from lyricwalld.providers.base import BaseProvider
from lyricwalld.metadata import clean_title

logger = logging.getLogger("lyricwalld.providers.lrclib")

def parse_lrc(lrc_text: str) -> list[dict[str, Any]]:
    lines = []
    for raw_line in lrc_text.splitlines():
        m = re.match(r"^\[(\d{2}):(\d{2})(?:\.(\d{2,3}))?\](.*)$", raw_line.strip())
        if m:
            mm, ss, ff, text = m.groups()
            fraction = float(f"0.{ff}") if ff else 0.0
            t = int(mm) * 60 + int(ss) + fraction
            lines.append({"t": t, "text": text.strip()})
    return lines

class LRCLIBProvider(BaseProvider):
    name = "lrclib"

    def __init__(self, timeout: int = 4, delay: float = 1.0) -> None:
        self.timeout = timeout
        self.delay = delay

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        base_url = "https://lrclib.net/api"
        headers = {"User-Agent": "LyricWall/1.0 (https://github.com/lyricwall)"}

        # 1. Prioritize search queries (cleaned title, track, artist + track) as YouTube metadata channel names often mismatch LRCLIB artists
        queries = []
        if title:
            queries.append(clean_title(title))
        if track:
            queries.append(track)
        if artist and track:
            queries.append(f"{artist} {track}")

        seen = set()
        for q in queries:
            if not q or q in seen:
                continue
            seen.add(q)
            try:
                resp = requests.get(f"{base_url}/search", params={"q": q}, headers=headers, timeout=self.timeout)
                time.sleep(self.delay)
                if resp.status_code == 429:
                    logger.error("LRCLIB rate limit (429) hit for query: %s", q)
                    return None
                if resp.status_code == 200:
                    results = resp.json()
                    if isinstance(results, list) and results:
                        for item in results:
                            synced = item.get("syncedLyrics")
                            plain = item.get("plainLyrics")
                            if synced:
                                lines = parse_lrc(synced)
                                if lines:
                                    return {"source": "lrclib_search", "synced": True, "lines": lines, "candidate": item}
                            elif plain:
                                lines = [{"t": 0.0, "text": ln} for ln in plain.splitlines() if ln.strip()]
                                return {"source": "lrclib_search", "synced": False, "lines": lines, "candidate": item}
            except requests.Timeout as exc:
                logger.error("LRCLIB search timeout for query %s: %s", q, exc)
                return None
            except requests.RequestException as exc:
                logger.error("LRCLIB search error for query %s: %s", q, exc)
                return None
            except Exception as exc:
                logger.error("LRCLIB unexpected error for query %s: %s", q, exc)

        # 2. Try exact get as secondary fallback if artist & track present
        if artist and track and duration > 0:
            try:
                params = {"artist_name": artist, "track_name": track, "duration": int(duration)}
                resp = requests.get(f"{base_url}/get", params=params, headers=headers, timeout=self.timeout)
                time.sleep(self.delay)
                if resp.status_code == 429:
                    logger.error("LRCLIB rate limit (429) on /get for %s - %s", artist, track)
                    return None
                if resp.status_code == 200:
                    data = resp.json()
                    synced = data.get("syncedLyrics")
                    plain = data.get("plainLyrics")
                    if synced:
                        lines = parse_lrc(synced)
                        if lines:
                            return {"source": "lrclib_get", "synced": True, "lines": lines, "candidate": data}
                    elif plain:
                        lines = [{"t": 0.0, "text": ln} for ln in plain.splitlines() if ln.strip()]
                        return {"source": "lrclib_get", "synced": False, "lines": lines, "candidate": data}
            except requests.Timeout as exc:
                logger.error("LRCLIB get timeout: %s", exc)
                return None
            except requests.RequestException as exc:
                logger.error("LRCLIB get error: %s", exc)
                return None
            except Exception as exc:
                logger.error("LRCLIB get unexpected error: %s", exc)

        return None


