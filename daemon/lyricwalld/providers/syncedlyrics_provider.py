"""syncedlyrics fallback provider."""
from __future__ import annotations

import logging
import time
from typing import Any
from lyricwalld.providers.base import BaseProvider
from lyricwalld.providers.lrclib import parse_lrc

logger = logging.getLogger("lyricwalld.providers.syncedlyrics")

class SyncedLyricsProvider(BaseProvider):
    name = "syncedlyrics"

    def __init__(self, timeout: int = 4, delay: float = 1.0) -> None:
        self.timeout = timeout
        self.delay = delay

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        try:
            import syncedlyrics
        except ImportError as exc:
            logger.error("syncedlyrics module not available: %s", exc)
            return None

        query = f"{artist} {track}" if artist and track else (track or title)
        if not query:
            return None

        try:
            lrc_text = syncedlyrics.search(query)
            time.sleep(self.delay)
            if lrc_text and isinstance(lrc_text, str):
                lines = parse_lrc(lrc_text)
                if lines:
                    return {
                        "source": "syncedlyrics",
                        "synced": True,
                        "lines": lines,
                        "candidate": {"name": query},
                    }
        except Exception as exc:
            logger.error("syncedlyrics search error for query '%s': %s", query, exc)

        return None


