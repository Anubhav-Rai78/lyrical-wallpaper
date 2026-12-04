"""Karalyr lyrics provider fallback."""
from __future__ import annotations
import urllib.request
import urllib.parse
import json
import re
from typing import Any
from lyricwalld.providers.base import BaseProvider

def parse_karalyr_lrc(lrc_text: str) -> list[dict[str, Any]]:
    lines = []
    for raw_line in lrc_text.splitlines():
        m = re.match(r"^\[(\d{2}):(\d{2})(?:\.(\d{2,3}))?\](.*)$", raw_line.strip())
        if m:
            mm, ss, ff, text = m.groups()
            fraction = float(f"0.{ff}") if ff else 0.0
            t = int(mm) * 60 + int(ss) + fraction
            lines.append({"t": t, "text": text.strip()})
    return lines

class KaralyrProvider(BaseProvider):
    name = "karalyr"

    def __init__(self, timeout: int = 4) -> None:
        self.timeout = timeout

    def search(self, artist: str, track: str) -> list[dict[str, Any]]:
        query = f"{artist} {track}".strip()
        if not query:
            return []
        url = f"https://karalyr.com/api/search?q={urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"User-Agent": "LyricWall/0.1.0"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    results = data if isinstance(data, list) else data.get("results", [])
                    candidates = []
                    for item in results:
                        candidates.append({
                            "id": str(item.get("id", "")),
                            "name": item.get("title", track),
                            "artistName": item.get("artist", artist),
                            "duration": item.get("duration", 0),
                            "syncedLyrics": item.get("syncedLyrics", ""),
                            "plainLyrics": item.get("plainLyrics", ""),
                            "source": self.name,
                        })
                    return candidates
        except Exception:
            pass
        return []

    def get_lyrics(self, candidate_id: str) -> dict[str, Any] | None:
        return None

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        candidates = self.search(artist, track or title)
        for item in candidates:
            synced_str = item.get("syncedLyrics", "")
            plain_str = item.get("plainLyrics", "")
            if synced_str:
                lines = parse_karalyr_lrc(synced_str)
                if lines:
                    return {
                        "synced": True,
                        "lines": lines,
                        "candidate": item,
                        "source": self.name,
                    }
            if plain_str:
                lines = [{"t": 0.0, "text": l} for l in plain_str.splitlines() if l.strip()]
                if lines:
                    return {
                        "synced": False,
                        "lines": lines,
                        "candidate": item,
                        "source": self.name,
                    }
        return None
