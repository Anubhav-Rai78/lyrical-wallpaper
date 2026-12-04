"""Audio-fingerprinting provider (shazamio) sampling chorus/verse timestamps from YouTube audio."""
from __future__ import annotations

import asyncio
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.shazam_fingerprint")


class ShazamFingerprintProvider(BaseProvider):
    name = "shazam_fingerprint"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def identify_and_fetch(self, video_url: str, duration: float, sub_providers: list[BaseProvider]) -> dict[str, Any] | None:
        if not video_url:
            return None
        try:
            from shazamio import Shazam
        except ImportError:
            return None

        # Sample chorus/verse (0:45-1:05) first to skip long music-video intros, then 0:15-0:35 for short clips
        sections = ["*0:45-1:05", "*0:15-0:35"] if (not duration or duration >= 70) else ["*0:15-0:35"]

        for sec_idx, section in enumerate(sections):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir)
                sample_path = tmp_path / f"clip_{sec_idx}.m4a"
                try:
                    cmd = [
                        "yt-dlp",
                        "--no-playlist",
                        "--extractor-args", "youtube:player_client=android,web",
                        "-f", "worstaudio[ext=m4a]/worstaudio/bestaudio",
                        "--download-sections", section,
                        "-o", str(sample_path),
                        video_url,
                    ]
                    subprocess.run(cmd, text=True, capture_output=True, timeout=25, check=False)
                    files = [p for p in tmp_path.iterdir() if p.is_file() and p.stat().st_size > 0]
                    if not files:
                        continue

                    async def _recognize() -> dict[str, Any]:
                        shazam = Shazam()
                        return await shazam.recognize(str(files[0]))

                    data = asyncio.run(_recognize())
                    track_info = data.get("track") or {}
                    real_title = (track_info.get("title") or "").strip()
                    real_artist = (track_info.get("subtitle") or "").strip()
                    if not real_title:
                        continue

                    logger.info("Shazam identified %s (%s) -> %s - %s", video_url, section, real_artist, real_title)
                    for prov in sub_providers:
                        res = prov.fetch(real_artist, real_title, duration, f"{real_artist} - {real_title}")
                        if res and res.get("lines"):
                            res["source"] = f"shazam+{res.get('source', prov.name)}"
                            res["candidate"] = {
                                "name": real_title,
                                "artistName": real_artist,
                                "source": "shazam_fingerprint",
                            }
                            return res
                except Exception as exc:
                    logger.debug("Shazam fingerprint miss (%s) for %s: %s", section, video_url, exc)
        return None
