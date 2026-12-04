"""Lightweight CPU Whisper ASR fallback using wave+numpy (bypasses PyAV errors) and 60s RAM auto-unload."""
from __future__ import annotations

import gc
import logging
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Any
import numpy as np
from lyricwalld.providers.base import BaseProvider

logger = logging.getLogger("lyricwalld.providers.whisper_asr")
_WHISPER_MODEL = None
_UNLOAD_TIMER: threading.Timer | None = None
_MODEL_LOCK = threading.Lock()


def _unload_model() -> None:
    global _WHISPER_MODEL
    with _MODEL_LOCK:
        if _WHISPER_MODEL is not None:
            _WHISPER_MODEL = None
            gc.collect()
            logger.info("Unloaded Whisper model after idle timeout to free RAM.")


def _schedule_unload(delay: float = 60.0) -> None:
    global _UNLOAD_TIMER
    if _UNLOAD_TIMER is not None:
        _UNLOAD_TIMER.cancel()
    _UNLOAD_TIMER = threading.Timer(delay, _unload_model)
    _UNLOAD_TIMER.daemon = True
    _UNLOAD_TIMER.start()


def _get_model():
    global _WHISPER_MODEL
    with _MODEL_LOCK:
        if _WHISPER_MODEL is None:
            from faster_whisper import WhisperModel
            _WHISPER_MODEL = WhisperModel(
                "small",
                device="cpu",
                compute_type="int8",
                cpu_threads=4,
                num_workers=1,
            )
        _schedule_unload(60.0)
        return _WHISPER_MODEL


def _load_wav_float32(wav_path: Path) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        audio_i16 = np.frombuffer(frames, dtype=np.int16)
        return audio_i16.astype(np.float32) / 32768.0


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
            return None

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            audio_out = tmp_path / "audio.%(ext)s"
            try:
                for fmt in ("bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio", "best"):
                    cmd = [
                        "yt-dlp",
                        "--no-playlist",
                        "--extractor-args", "youtube:player_client=android,web",
                        "-f", fmt,
                        "-o", str(audio_out),
                        video_url,
                    ]
                    subprocess.run(cmd, text=True, capture_output=True, timeout=45, check=False)
                    files = [p for p in tmp_path.iterdir() if p.is_file() and p.stat().st_size > 0]
                    if files:
                        break
                else:
                    return None

                wav_path = tmp_path / "clean_16k.wav"
                subprocess.run(
                    ["ffmpeg", "-y", "-i", str(files[0]), "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(wav_path)],
                    capture_output=True,
                    timeout=25,
                    check=False,
                )
                if not wav_path.exists() or wav_path.stat().st_size == 0:
                    return None

                audio_np = _load_wav_float32(wav_path)
                if audio_np.size == 0:
                    return None

                model = _get_model()
                segments, _info = model.transcribe(
                    audio_np,
                    beam_size=2,
                    vad_filter=False,
                    condition_on_previous_text=False,
                )
                _schedule_unload(60.0)

                lines: list[dict[str, Any]] = []
                last_t = -1.0
                for seg in segments:
                    txt = (seg.text or "").strip()
                    if not txt or len(txt) < 2:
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
                            "name": title or "Whisper Audio Transcription",
                            "source": "whisper_asr",
                        },
                    }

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
