"""Direct YouTube TimedText caption provider anchored strictly to the video ID."""
from __future__ import annotations

import logging
import re
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.yt_transcript_api")


def _extract_video_id(video_url_or_id: str) -> str:
    s = (video_url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else ""


class YTTranscriptAPIProvider(BaseProvider):
    name = "yt_transcript_api"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def fetch_video(self, video_url: str, title: str = "") -> dict[str, Any] | None:
        vid_id = _extract_video_id(video_url)
        if not vid_id:
            return None
        try:
            from youtube_transcript_api import YouTubeTranscriptApi

            ytt = YouTubeTranscriptApi()
            tracks_all = list(ytt.list(vid_id))
            if not tracks_all:
                return None

            # If a video has both a native non-English track and an English translation, prefer the native track
            chosen = None
            preferred_langs = ("en", "hi", "pa", "ur", "kn", "ta", "te", "bn", "mr", "gu")
            for pass_filter in (
                lambda t: (not t.is_generated) and any(t.language_code.lower().startswith(c) for c in preferred_langs),
                lambda t: t.is_generated and any(t.language_code.lower().startswith(c) for c in preferred_langs),
                lambda t: not t.is_generated,
                lambda t: True,
            ):
                for tr in tracks_all:
                    if pass_filter(tr):
                        chosen = tr
                        break
                if chosen is not None:
                    break

            if chosen is None:
                return None

            entries = chosen.fetch()
            lines: list[dict[str, Any]] = []
            last_t = -1.0
            for item in entries:
                raw_txt = item.text if hasattr(item, "text") else item.get("text", "")
                start_val = item.start if hasattr(item, "start") else item.get("start", 0.0)
                cleaned = re.sub(r"\[(?:Music|Applause|Cheering|Laughter)\]", "", str(raw_txt), flags=re.IGNORECASE)
                cleaned = re.sub(r"\s+", " ", cleaned).strip()
                if not cleaned:
                    continue
                t_val = max(float(start_val), last_t + 0.05) if last_t >= 0 else float(start_val)
                lines.append({"t": round(t_val, 3), "text": cleaned})
                last_t = t_val

            if len(lines) >= 2:
                return {
                    "source": "yt_transcript_api",
                    "synced": True,
                    "lines": lines,
                    "candidate": {
                        "name": title or vid_id,
                        "source": "yt_transcript_api",
                    },
                }
        except Exception as exc:
            logger.debug("youtube-transcript-api miss for %s: %s", vid_id, exc)
        return None
