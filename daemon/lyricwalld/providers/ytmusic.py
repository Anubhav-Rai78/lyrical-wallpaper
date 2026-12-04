"""Direct video_id -> YouTube Music lyrics & canonical metadata provider (zero keyword guessing)."""
from __future__ import annotations

import logging
import re
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.ytmusic")


def _extract_video_id(video_url_or_id: str) -> str:
    s = (video_url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else ""


class YTMusicProvider(BaseProvider):
    name = "ytmusic"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def fetch_by_video_id(
        self,
        video_url: str,
        duration: float,
        lrc_providers: list[BaseProvider],
    ) -> dict[str, Any] | None:
        vid_id = _extract_video_id(video_url)
        if not vid_id:
            return None
        try:
            from ytmusicapi import YTMusic

            yt = YTMusic()
            wp = yt.get_watch_playlist(videoId=vid_id)
            tracks = wp.get("tracks") or []
            canonical_title = ""
            canonical_artist = ""
            if tracks and isinstance(tracks[0], dict):
                canonical_title = (tracks[0].get("title") or "").strip()
                artists_list = tracks[0].get("artists") or []
                if artists_list and isinstance(artists_list[0], dict):
                    canonical_artist = (artists_list[0].get("name") or "").strip()

            # 1. If we got verified canonical artist+title from the video ID, try studio-synced LRC first
            if canonical_title and canonical_artist:
                for prov in lrc_providers:
                    res = prov.fetch(
                        canonical_artist,
                        canonical_title,
                        duration,
                        f"{canonical_artist} - {canonical_title}",
                    )
                    if res and res.get("synced") and res.get("lines"):
                        res["source"] = f"ytmusic_id+{res.get('source', prov.name)}"
                        res["candidate"] = {
                            "name": canonical_title,
                            "artistName": canonical_artist,
                            "source": "ytmusic",
                        }
                        return res

            # 2. Pull official lyrics attached directly to this video_id on YouTube Music
            browse_id = wp.get("lyrics")
            if browse_id:
                lyr = yt.get_lyrics(browse_id)
                raw_lyrics = lyr.get("lyrics") if isinstance(lyr, dict) else None
                has_ts = bool(lyr.get("hasTimestamps")) if isinstance(lyr, dict) else False

                lines: list[dict[str, Any]] = []
                if has_ts and isinstance(raw_lyrics, list):
                    last_t = -1.0
                    for entry in raw_lyrics:
                        txt = getattr(entry, "text", None) or (entry.get("text") if isinstance(entry, dict) else "")
                        st_ms = getattr(entry, "start_time", None)
                        if st_ms is None and isinstance(entry, dict):
                            st_ms = entry.get("start_time", 0)
                        txt = str(txt or "").strip()
                        if not txt:
                            continue
                        t_sec = float(st_ms or 0) / 1000.0
                        t_val = max(t_sec, last_t + 0.05) if last_t >= 0 else t_sec
                        lines.append({"t": round(t_val, 3), "text": txt})
                        last_t = t_val
                    if len(lines) >= 2:
                        return {
                            "source": "ytmusic_synced",
                            "synced": True,
                            "lines": lines,
                            "candidate": {
                                "name": canonical_title or vid_id,
                                "artistName": canonical_artist,
                                "source": "ytmusic",
                            },
                        }
                elif isinstance(raw_lyrics, str) and raw_lyrics.strip():
                    for ln in raw_lyrics.splitlines():
                        txt = ln.strip()
                        if txt:
                            lines.append({"t": 0.0, "text": txt})
                    if len(lines) >= 2:
                        return {
                            "source": "ytmusic_lyrics",
                            "synced": False,
                            "lines": lines,
                            "candidate": {
                                "name": canonical_title or vid_id,
                                "artistName": canonical_artist,
                                "source": "ytmusic",
                            },
                        }
        except Exception as exc:
            logger.debug("YTMusic lookup miss for %s: %s", vid_id, exc)
        return None
