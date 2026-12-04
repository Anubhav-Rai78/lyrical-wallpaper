"""YouTube manual & auto-generated captions fallback provider."""
from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.ytcaptions")


def _parse_timestamp(ts: str) -> float:
    ts = ts.strip().split()[0]
    bits = ts.replace(",", ".").split(":")
    if len(bits) == 3:
        return float(bits[0]) * 3600.0 + float(bits[1]) * 60.0 + float(bits[2])
    if len(bits) == 2:
        return float(bits[0]) * 60.0 + float(bits[1])
    return 0.0


def parse_vtt(vtt_text: str) -> list[dict[str, Any]]:
    """Parse VTT subtitles/auto-captions into clean, deduplicated, monotonic timed lines."""
    raw_entries: list[tuple[float, str]] = []
    for block in re.split(r"\r?\n\r?\n", vtt_text):
        block = block.strip()
        if not block or block.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        sub_lines = block.splitlines()
        time_line_idx = -1
        for idx, sl in enumerate(sub_lines):
            if "-->" in sl:
                time_line_idx = idx
                break
        if time_line_idx == -1:
            continue

        parts = sub_lines[time_line_idx].split("-->")
        if len(parts) != 2:
            continue

        try:
            start_t = _parse_timestamp(parts[0])
        except Exception:
            continue

        for raw_ln in sub_lines[time_line_idx + 1:]:
            cleaned = re.sub(r"<[^>]+>", "", raw_ln)
            cleaned = re.sub(r"\[(?:Music|Applause|Cheering|Laughter)\]", "", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            if cleaned:
                raw_entries.append((start_t, cleaned))

    # Deduplicate rolling auto-caption lines while keeping monotonic timestamps
    lines: list[dict[str, Any]] = []
    last_text = ""
    last_t = -1.0
    for start_t, txt in raw_entries:
        if txt == last_text:
            continue
        # Skip partial prefix duplicates emitted by YouTube live-scroll VTT
        if lines and last_text and txt.startswith(last_text) and (start_t - last_t) < 2.5:
            lines[-1]["text"] = txt
            last_text = txt
            continue
        if lines and last_text and last_text.endswith(txt) and (start_t - last_t) < 2.5:
            continue
        t_clamped = max(start_t, last_t + 0.05) if last_t >= 0 else start_t
        lines.append({"t": round(t_clamped, 3), "text": txt})
        last_text = txt
        last_t = t_clamped

    return lines


def _pick_best_vtt(vtt_files: list[Path]) -> Path:
    def score(p: Path) -> tuple[int, int]:
        name = p.name.lower()
        # Prefer original/English/Hindi tracks first, then any available caption track
        lang_rank = 0
        if ".en." in name or ".en-" in name:
            lang_rank = 3
        elif ".hi." in name or ".hi-" in name:
            lang_rank = 2
        else:
            lang_rank = 1
        return (lang_rank, p.stat().st_size)

    return max(vtt_files, key=score)


class YTCaptionsProvider(BaseProvider):
    name = "ytcaptions"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def fetch_video(self, video_url: str, title: str = "") -> dict[str, Any] | None:
        if not video_url:
            return None
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            try:
                cmd = [
                    "yt-dlp",
                    "--skip-download",
                    "--no-playlist",
                    "--extractor-args", "youtube:player_client=android,web",
                    "--write-subs",
                    "--write-auto-subs",
                    "--ignore-errors",
                    "--sub-langs", "hi.*,pa.*,ur.*,kn.*,ta.*,te.*,bn.*,en.*",
                    "--sub-format", "vtt",
                    "-o", str(tmp_path / "sub"),
                    video_url,
                ]
                subprocess.run(cmd, text=True, capture_output=True, timeout=25, check=False)

                vtt_files = [p for p in tmp_path.glob("*.vtt") if p.stat().st_size > 0]
                if not vtt_files:
                    return None

                vtt_path = _pick_best_vtt(vtt_files)
                content = vtt_path.read_text(encoding="utf-8", errors="ignore")
                lines = parse_vtt(content)

                if len(lines) >= 4:
                    return {
                        "source": "ytcaptions",
                        "synced": True,
                        "lines": lines,
                        "candidate": {
                            "name": title or vtt_path.stem,
                            "vtt": vtt_path.name,
                            "source": "ytcaptions",
                        },
                    }
            except Exception as exc:
                logger.error("ytcaptions extraction error for %s: %s", video_url, exc)
        return None
