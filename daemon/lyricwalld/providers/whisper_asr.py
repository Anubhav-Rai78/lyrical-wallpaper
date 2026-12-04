"""Title-agnostic local Speech-to-Text (faster-whisper) fallback for any YouTube video."""
from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.whisper_asr")
_WHISPER_MODEL = None


def _get_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    from faster_whisper import WhisperModel
    _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
    return _WHISPER_MODEL


class WhisperASRProvider(BaseProvider):
    name = "whisper_asr"

    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        return None

    def fetch_video(self, video_url: str, title: str = "") -> dict[str, Any] | None:
        if not video_url:
            return None
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            logger.warning("faster-whisper not installed; skipping audio transcription.")
            return None

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            audio_out = tmp_path / "audio.%(ext)s"
            try:
                cmd = [
                    "yt-dlp",
                    "--no-playlist",
                    "--extractor-args", "youtube:player_client=android,web",
                    "-f", "worstaudio[ext=m4a]/worstaudio/bestaudio",
                    "--max-filesize", "30M",
                    "-o", str(audio_out),
                    video_url,
                ]
                subprocess.run(cmd, text=True, capture_output=True, timeout=35, check=False)
                files = [p for p in tmp_path.iterdir() if p.is_file() and p.stat().st_size > 0]
                if not files:
                    return None

                model = _get_model()
                # First pass with VAD; second pass without VAD if vocals are soft/mixed with heavy music
                for use_vad in (True, False):
                    segments, _info = model.transcribe(
                        str(files[0]),
                        beam_size=1,
                        vad_filter=use_vad,
                        condition_on_previous_text=False,
                    )
                    lines: list[dict[str, Any]] = []
                    last_t = -1.0
                    for seg in segments:
                        txt = (seg.text or "").strip()
                        if not txt:
                            continue
                        t_val = max(float(seg.start), last_t + 0.05) if last_t >= 0 else float(seg.start)
                        lines.append({"t": round(t_val, 3), "text": txt})
                        last_t = t_val

                    if lines:
                        return {
                            "source": "whisper_asr",
                            "synced": True,
                            "lines": lines,
                            "candidate": {
                                "name": title or "Audio Transcription",
                                "source": "whisper_asr",
                            },
                        }

                # Purely instrumental audio downloaded successfully with zero spoken words
                return {
                    "source": "whisper_asr",
                    "synced": True,
                    "lines": [{"t": 0.0, "text": f"♪ Instrumental — {title or 'Audio Track'} ♪"}],
                    "candidate": {
                        "name": title or "Instrumental Track",
                        "source": "whisper_asr",
                    },
                }
            except Exception as exc:
                logger.error("Whisper ASR failed for %s: %s", video_url, exc)
        return None
