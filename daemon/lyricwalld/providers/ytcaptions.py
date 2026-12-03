"""YouTube captions fallback provider."""
from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.ytcaptions")

def parse_vtt(vtt_text: str) -> list[dict[str, Any]]:
    lines = []
    seen = set()
    for block in vtt_text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        sub_lines = block.splitlines()
        time_line_idx = -1
        for idx, sl in enumerate(sub_lines):
            if "-->" in sl:
                time_line_idx = idx
                break
        if time_line_idx == -1:
            continue
        
        time_str = sub_lines[time_line_idx]
        parts = time_str.split("-->")
        if len(parts) != 2:
            continue
        
        def parse_timestamp(ts: str) -> float:
            ts = ts.strip().split()[0]
            bits = ts.replace(",", ".").split(":")
            if len(bits) == 3:
                return float(bits[0]) * 3600 + float(bits[1]) * 60 + float(bits[2])
            elif len(bits) == 2:
                return float(bits[0]) * 60 + float(bits[1])
            return 0.0

        try:
            start_t = parse_timestamp(parts[0])
        except Exception:
            continue
            
        text_content = "\n".join(sub_lines[time_line_idx + 1:])
        text_content = re.sub(r"<[^>]+>", "", text_content).strip()
        if text_content and text_content not in seen:
            seen.add(text_content)
            lines.append({"t": start_t, "text": text_content})
            
    return lines

class YTCaptionsProvider(BaseProvider):
    name = "ytcaptions"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def fetch_video(self, video_url: str) -> dict[str, Any] | None:
        if not video_url:
            return None
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            try:
                cmd = [
                    "yt-dlp",
                    "--skip-download",
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-format", "vtt",
                    "-o", str(tmp_path / "sub"),
                    video_url,
                ]
                subprocess.run(cmd, text=True, capture_output=True, timeout=15, check=True)
                
                vtt_files = list(tmp_path.glob("*.vtt"))
                if not vtt_files:
                    return None
                    
                vtt_path = vtt_files[0]
                content = vtt_path.read_text(encoding="utf-8", errors="ignore")
                lines = parse_vtt(content)
                
                if len(lines) >= 10:
                    last_t = -1.0
                    monotonic = True
                    for l in lines:
                        if l["t"] < last_t:
                            monotonic = False
                            break
                        last_t = l["t"]
                    if monotonic:
                        return {
                            "source": "ytcaptions",
                            "synced": True,
                            "lines": lines,
                            "candidate": {"vtt": vtt_path.name},
                        }
            except Exception as exc:
                logger.error("ytcaptions extraction error for %s: %s", video_url, exc)
        return None


