"""mpv IPC playback & non-blocking synced-lyrics controller."""
from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import threading
import time
from typing import Any

from lyricwalld.config import get_cache_dir, get_runtime_dir, save_config

logger = logging.getLogger("lyricwalld.player")
MPV_SOCKET = str(get_runtime_dir() / "mpv.sock")


class MPVPlayer:
    def __init__(self, socket_path: str = MPV_SOCKET) -> None:
        self.socket_path = socket_path
        self.process: subprocess.Popen[str] | None = None
        self.privacy_mode = False
        self.script_mode = "romanized"
        self.queue: list[dict[str, Any]] = []
        self.current_index = 0
        self.romanizer_backend = "auto"
        self.audio_enabled = False
        self.auto_next = True
        self.loop_queue = True
        self.position_ms = 0.0
        self.duration_ms = 210000.0
        self.playing = False
        self.paused = False
        self.current_lines: list[dict[str, Any]] = []
        self.last_error = ""
        self.consecutive_track_failures = 0
        self._last_tick_time = time.time()
        self._mono_anchor = time.monotonic()
        self._pos_anchor_ms = 0.0
        self._stopped_by_user = False
        self._track_generation = 0
        self.queue_rev = 0
        self._playlist_source = ""
        self._sync_in_progress = False
        self._lock = threading.RLock()
        threading.Thread(target=self._playlist_auto_sync_loop, daemon=True).start()
        try:
            if os.path.exists(self.socket_path):
                os.unlink(self.socket_path)
        except Exception:
            pass

    def start_daemon(self, initial_urls: list[str] | None = None) -> bool:
        if not self.audio_enabled:
            logger.info("Audio is disabled; skipping mpv start.")
            return False
        if self.is_running():
            return True

        try:
            subprocess.run(["pkill", "-f", f"mpv.*{self.socket_path}"], check=False, stderr=subprocess.DEVNULL)
        except Exception:
            pass

        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except Exception:
                pass

        cmd = [
            "mpv",
            "--idle=yes",
            "--no-video",
            "--load-scripts=no",
            "--no-input-terminal",
            f"--input-ipc-server={self.socket_path}",
            "--audio-display=no",
        ]
        if initial_urls:
            cmd.extend(initial_urls)

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            for _ in range(25):
                if os.path.exists(self.socket_path):
                    break
                time.sleep(0.1)
            return self.is_running()
        except Exception as exc:
            logger.error("Failed to start mpv process: %s", exc)
            return False

    def _track_watch_url(self, track: dict[str, Any]) -> str:
        url = str(track.get("url") or "").strip()
        if url.startswith("http"):
            return url
        vid = str(track.get("id") or "").strip()
        if vid:
            return f"https://www.youtube.com/watch?v={vid}"
        return ""

    def set_audio(self, enabled: bool) -> bool:
        self.audio_enabled = bool(enabled)
        if self.audio_enabled:
            if not self.is_running():
                self.start_daemon()
            if self.queue and 0 <= self.current_index < len(self.queue):
                url = self._track_watch_url(self.queue[self.current_index])
                if url:
                    self.load_url(url)
                    if self.position_ms > 0:
                        time.sleep(0.15)
                        self.seek(self.position_ms / 1000.0)
                    if self.paused or not self.playing:
                        self.command(["set_property", "pause", True])
        else:
            self.stop()
        return True

    def set_auto_next(self, enabled: bool) -> bool:
        self.auto_next = bool(enabled)
        return True

    def set_loop_queue(self, enabled: bool) -> bool:
        self.loop_queue = bool(enabled)
        return True

    def _sync_mono_anchor(self, pos_ms: float | None = None) -> None:
        if pos_ms is not None:
            self._pos_anchor_ms = max(0.0, float(pos_ms))
            self.position_ms = self._pos_anchor_ms
        else:
            self._pos_anchor_ms = max(0.0, float(self.position_ms))
        self._mono_anchor = time.monotonic()

    def tick(self) -> None:
        now_mono = time.monotonic()
        self._last_tick_time = time.time()

        if self.audio_enabled and os.path.exists(self.socket_path):
            paused_prop = self.get_property("pause")
            time_pos = self.get_property("time-pos")
            duration = self.get_property("duration")
            idle = self.get_property("idle-active")
            eof_prop = self.get_property("eof-reached")
            is_idle = bool(idle)

            if time_pos is not None:
                if not is_idle:
                    self._mpv_started_current = True
                pending_seek = getattr(self, "_pending_seek_sec", None)
                if pending_seek is not None and not is_idle:
                    self._pending_seek_sec = None
                    self.command(["seek", float(pending_seek), "absolute"])
                    self.position_ms = float(pending_seek) * 1000.0
                else:
                    self.position_ms = float(time_pos) * 1000.0
                self._sync_mono_anchor(self.position_ms)

            if duration is not None and float(duration) > 0:
                self.duration_ms = float(duration) * 1000.0
            if paused_prop is not None:
                self.paused = bool(paused_prop)

            started = bool(getattr(self, "_mpv_started_current", False))
            # Stay in "playing" state while mpv buffers a newly activated track
            self.playing = not self.paused and (not is_idle or not started)

            near_end = started and self.duration_ms > 0 and self.position_ms >= self.duration_ms - 350
            is_eof = started and bool(eof_prop)
            ended_idle = started and is_idle and not self.paused and not getattr(self, "_stopped_by_user", False)
            if (near_end or is_eof or ended_idle) and self.auto_next:
                self.next_track()
        else:
            if self.playing and not self.paused:
                self.position_ms = self._pos_anchor_ms + max(0.0, (now_mono - self._mono_anchor) * 1000.0)
                if self.duration_ms > 0 and self.position_ms >= self.duration_ms:
                    if self.auto_next:
                        self.next_track()
                    else:
                        self._sync_mono_anchor(self.duration_ms)
                        self.playing = False

    def is_running(self) -> bool:
        if not os.path.exists(self.socket_path):
            return False
        res = self._send_command(["get_property", "idle-active"])
        return res is not None and res.get("error") == "success"

    def _send_command(self, command: list[Any]) -> dict[str, Any] | None:
        if not os.path.exists(self.socket_path):
            return None
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(0.4)
            sock.connect(self.socket_path)
            req = json.dumps({"command": command}) + "\n"
            sock.sendall(req.encode("utf-8"))
            data = sock.recv(8192)
            sock.close()
            if data:
                return json.loads(data.decode("utf-8"))
        except Exception:
            pass
        return None

    def command(self, cmd: list[Any]) -> bool:
        res = self._send_command(cmd)
        return res is not None and res.get("error") == "success"

    def get_property(self, prop: str) -> Any:
        res = self._send_command(["get_property", prop])
        if res and res.get("error") == "success":
            return res.get("data")
        return None

    def stop(self) -> bool:
        self._stopped_by_user = True
        self._sync_mono_anchor(0.0)
        success = self.command(["stop"])
        try:
            subprocess.run(["pkill", "-f", f"mpv.*{self.socket_path}"], check=False, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=1.5)
            except Exception:
                pass
            self.process = None
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except Exception:
                pass
        return success

    def pause(self) -> bool:
        if self.playing and not self.paused:
            self.position_ms = self._pos_anchor_ms + max(0.0, (time.monotonic() - self._mono_anchor) * 1000.0)
        self._sync_mono_anchor(self.position_ms)
        self.paused = not self.paused
        self.playing = not self.paused
        self._last_tick_time = time.time()
        if self.audio_enabled and os.path.exists(self.socket_path):
            self.command(["set_property", "pause", self.paused])
        return True

    def seek(self, seconds: float) -> bool:
        sec = max(0.0, float(seconds))
        self._sync_mono_anchor(sec * 1000.0)
        self.position_ms = sec * 1000.0
        self._last_tick_time = time.time()
        if self.audio_enabled and os.path.exists(self.socket_path):
            if self.get_property("time-pos") is None:
                self._pending_seek_sec = sec
                return True
            self._pending_seek_sec = None
            return self.command(["seek", sec, "absolute"])
        return True

    def play(self) -> bool:
        self._stopped_by_user = False
        self._sync_mono_anchor(self.position_ms)
        self.playing = True
        self.paused = False
        self._last_tick_time = time.time()
        if self.audio_enabled:
            if not self.is_running():
                self.start_daemon()
                if self.queue and 0 <= self.current_index < len(self.queue):
                    url = self._track_watch_url(self.queue[self.current_index])
                    if url:
                        self.load_url(url)
            else:
                return self.command(["set_property", "pause", False])
        return True

    def _format_lines_for_script(self, track: dict[str, Any]) -> list[dict[str, Any]]:
        orig = track.get("original_lines") or track.get("lines") or []
        rom = track.get("romanized_lines")
        chosen = rom if (self.script_mode == "romanized" and rom) else orig
        formatted: list[dict[str, Any]] = []
        for idx, line in enumerate(chosen):
            if isinstance(line, str):
                formatted.append({"t": idx * 5.0, "text": line})
                continue
            t_val = line.get("t")
            if t_val is None and line.get("time_ms") is not None:
                t_val = float(line["time_ms"]) / 1000.0
            if t_val is None:
                t_val = idx * 5.0
            txt = (
                line.get("romanized" if self.script_mode == "romanized" else "original")
                or line.get("text")
                or ""
            )
            formatted.append({"t": float(t_val), "text": str(txt)})
        return formatted

    def _apply_cached_if_available(self, track: dict[str, Any]) -> bool:
        """Load already-cached lyrics from disk in <1ms without blocking on network."""
        if track.get("original_lines"):
            return True
        vid_id = str(track.get("id") or "")
        if not vid_id:
            return False
        try:
            from lyricwalld.cache import load_cache
            cached = load_cache(vid_id, ttl_hours=24, force=False)
            if cached and cached.get("status") != "nothing" and cached.get("lines"):
                raw_lines = cached.get("lines") or []
                track["original_lines"] = raw_lines
                track["romanized_lines"] = cached.get("romanized_lines") or raw_lines
                track["lyric_mode"] = "synced" if cached.get("status") == "synced" else "plain"
                return True
        except Exception:
            pass
        return False

    def _resolve_track_lyrics(self, track: dict[str, Any], force: bool = False) -> None:
        if not force and track.get("original_lines"):
            return
        title = str(track.get("title") or "")
        if title in ("", "Unknown", "[Private video]", "[Deleted video]"):
            track["original_lines"] = []
            track["lyric_mode"] = "plain"
            return
        try:
            from lyricwalld.resolve import resolve_video

            entry = {
                "id": track.get("id", ""),
                "url": self._track_watch_url(track),
                "title": title,
                "artist": track.get("artist", ""),
                "duration": int(track.get("duration_ms", 210000) / 1000),
            }
            res = resolve_video(entry, force=force, no_cache=False)
            raw_lines = res.get("lines") or []
            status = res.get("status", "nothing")
            if not raw_lines and res.get("plain_lyrics"):
                raw_lines = [
                    {"t": i * 4.0, "text": ln.strip()}
                    for i, ln in enumerate(str(res["plain_lyrics"]).splitlines())
                    if ln.strip()
                ]
            track["original_lines"] = raw_lines
            track["romanized_lines"] = res.get("romanized_lines") or raw_lines
            track["lyric_mode"] = "synced" if status == "synced" else "plain"
        except Exception as exc:
            logger.warning("Lyrics resolution failed for %s: %s", track.get("title"), exc)
            track["original_lines"] = []
            track["lyric_mode"] = "plain"

    def _resolve_in_background(self, index: int, gen: int) -> None:
        if not (0 <= index < len(self.queue)):
            return
        track = self.queue[index]
        self._resolve_track_lyrics(track, force=False)
        with self._lock:
            if self._track_generation == gen and self.current_index == index:
                lines = self._format_lines_for_script(track)
                if lines:
                    self.current_lines = lines
                else:
                    self.current_lines = [
                        {"t": 0.0, "text": track.get("title", "Unknown Track")},
                        {"t": 5.0, "text": f"No lyrics or captions available ({track.get('artist', 'YouTube')})"},
                    ]

    def _window_indices(self, center: int) -> set[int]:
        n = len(self.queue)
        if n <= 0:
            return set()
        if n == 1:
            return {0}
        if n == 2:
            return {0, 1}
        return {(center - 1) % n, center % n, (center + 1) % n}

    def _evict_outside_window(self, center: int) -> None:
        keep = self._window_indices(center)
        for j, tr in enumerate(self.queue):
            if j not in keep and ("original_lines" in tr or "romanized_lines" in tr):
                tr.pop("original_lines", None)
                tr.pop("romanized_lines", None)
                tr["lyric_mode"] = "pending"

    def _prepare_neighbor_slot(self, idx: int, gen: int) -> None:
        n = len(self.queue)
        if n <= 1:
            return
        idx %= n
        with self._lock:
            if self._track_generation != gen or idx not in self._window_indices(self.current_index):
                return
            tr = self.queue[idx]
            if tr.get("original_lines"):
                return
            if self._apply_cached_if_available(tr):
                return
        # Not in disk cache yet: resolve only this single neighbor track in background
        self._resolve_track_lyrics(tr, force=False)
        with self._lock:
            if idx not in self._window_indices(self.current_index):
                tr.pop("original_lines", None)
                tr.pop("romanized_lines", None)
                tr["lyric_mode"] = "pending"

    def _activate_track(self, index: int) -> bool:
        if not self.queue:
            return False
        n = len(self.queue)
        with self._lock:
            self._track_generation += 1
            gen = self._track_generation
            self._stopped_by_user = False
            self._mpv_started_current = False
            self._pending_seek_sec = None
            self.current_index = int(index) % n
            track = self.queue[self.current_index]

            # Evict lyric arrays for every song outside {(i-1)%N, i, (i+1)%N} -> O(1) RAM
            self._evict_outside_window(self.current_index)

            # Update playback clock & metadata IMMEDIATELY (0ms network wait)
            self.duration_ms = float(track.get("duration_ms") or 210000.0)
            self._sync_mono_anchor(0.0)
            self.playing = True
            self.paused = False
            self._last_tick_time = time.time()

            has_cached = bool(track.get("original_lines")) or self._apply_cached_if_available(track)
            if has_cached:
                self.current_lines = self._format_lines_for_script(track)
            else:
                self.current_lines = [
                    {"t": 0.0, "text": track.get("title", "Loading Track...")},
                    {"t": 2.0, "text": "Fetching synced lyrics & captions..."},
                ]
                threading.Thread(
                    target=self._resolve_in_background,
                    args=(self.current_index, gen),
                    daemon=True,
                ).start()

            # Preload ONLY next ((i+1)%N) and prev ((i-1)%N) slots in background
            if n > 1:
                nxt_idx = (self.current_index + 1) % n
                prv_idx = (self.current_index - 1) % n
                threading.Thread(target=self._prepare_neighbor_slot, args=(nxt_idx, gen), daemon=True).start()
                if prv_idx != nxt_idx:
                    threading.Thread(target=self._prepare_neighbor_slot, args=(prv_idx, gen), daemon=True).start()

        if self.consecutive_track_failures >= 3:
            self.playing = False
            self.paused = True
            self.last_error = "Circuit breaker tripped: 3 consecutive track loading/playback failures."
            return False

        if self.audio_enabled:
            if not self.is_running():
                self.start_daemon()
            url = self._track_watch_url(track)
            ok_load = False
            if url:
                ok_load = self.load_url(url)
            if url and not ok_load:
                self.consecutive_track_failures += 1
            else:
                self.consecutive_track_failures = 0

            if self.consecutive_track_failures >= 3:
                self.playing = False
                self.paused = True
                self.last_error = "Circuit breaker tripped: 3 consecutive track loading/playback failures."
                return False
        return True

    def next_track(self) -> bool:
        if not self.queue:
            return False
        nxt = self.current_index + 1
        if nxt >= len(self.queue):
            if self.loop_queue:
                nxt = 0
            else:
                self.playing = False
                return False
        return self._activate_track(nxt)

    def prev_track(self) -> bool:
        if not self.queue:
            return False
        if self.current_index == 0 and self.loop_queue:
            return self._activate_track(len(self.queue) - 1)
        prv = max(0, self.current_index - 1)
        return self._activate_track(prv)

    def load_url(self, url: str, append: bool = False) -> bool:
        flag = "append-play" if append else "replace"
        return self.command(["loadfile", url, flag])

    def get_status(self) -> dict[str, Any]:
        if time.time() - self._last_tick_time > 0.15:
            self.tick()
        title = (
            self.queue[self.current_index].get("title", "")
            if self.queue and 0 <= self.current_index < len(self.queue)
            else ""
        )
        state = "playing" if self.playing else ("paused" if self.paused else "stopped")
        return {
            "state": state,
            "time_pos": self.position_ms / 1000.0,
            "duration": self.duration_ms / 1000.0,
            "media_title": title,
            "filename": "",
            "paused": self.paused,
            "volume": 100.0 if self.audio_enabled else 0.0,
            "audio_enabled": self.audio_enabled,
            "auto_next": self.auto_next,
            "position_ms": self.position_ms,
            "duration_ms": self.duration_ms,
        }

    def set_privacy(self, active: bool) -> bool:
        prev = self.privacy_mode
        self.privacy_mode = bool(active)
        if prev and not self.privacy_mode:
            self._sync_mono_anchor(self.position_ms)
        return True

    def toggle_privacy(self) -> bool:
        prev = self.privacy_mode
        self.privacy_mode = not self.privacy_mode
        if prev and not self.privacy_mode:
            self._sync_mono_anchor(self.position_ms)
        return self.privacy_mode

    def set_script_mode(self, mode: str) -> str:
        m = mode.lower()
        if m in ("romanized", "original"):
            self.script_mode = m
            if self.queue and 0 <= self.current_index < len(self.queue):
                self.current_lines = self._format_lines_for_script(self.queue[self.current_index])
        return self.script_mode

    def toggle_script_mode(self) -> str:
        return self.set_script_mode("original" if self.script_mode == "romanized" else "romanized")

    def load_fallback_track(self) -> None:
        fallback_json = get_cache_dir() / "fallback_track.json"
        if fallback_json.exists():
            try:
                data = json.loads(fallback_json.read_text(encoding="utf-8"))
                self.queue = [{
                    "index": 0,
                    "id": "4NRXx6U8ABQ",
                    "url": data.get("url", "https://youtu.be/4NRXx6U8ABQ"),
                    "title": data.get("title", "Offline / Secondary Fallback"),
                    "artist": data.get("artist", "YouTube (4NRXx6U8ABQ)"),
                    "duration_ms": data.get("duration_ms", 210000),
                    "lyric_mode": "synced",
                    "original_lines": data.get("lines", []),
                    "fallback": True,
                }]
                self._activate_track(0)
                return
            except Exception:
                pass
        self.queue = [{
            "index": 0,
            "id": "4NRXx6U8ABQ",
            "url": "https://youtu.be/4NRXx6U8ABQ",
            "title": "Offline / Secondary Fallback",
            "artist": "YouTube (4NRXx6U8ABQ)",
            "duration_ms": 210000,
            "lyric_mode": "plain",
            "original_lines": [
                {"t": 0.0, "text": "Offline secondary fallback track active."},
                {"t": 10.0, "text": "Connect to internet or load a valid YouTube URL."},
            ],
            "fallback": True,
        }]
        self._activate_track(0)

    def _fetch_playlist_queue_fast(self, source: str) -> list[dict[str, Any]]:
        """Fetch ordered playlist metadata using fast ytmusicapi (~1.2s), falling back to yt-dlp."""
        from urllib.parse import parse_qs, urlparse
        from pathlib import Path as _Path

        pl_ids = parse_qs(urlparse(source).query).get("list") or []
        auth_file = _Path.home() / ".config/lyricwall/ytmusic_browser.json"
        if pl_ids and auth_file.exists():
            try:
                from ytmusicapi import YTMusic
                yt = YTMusic(str(auth_file))
                pl = yt.get_playlist(pl_ids[0], limit=None)
                tracks = [t for t in (pl.get("tracks") or []) if t.get("videoId")]
                if tracks:
                    out: list[dict[str, Any]] = []
                    for idx, t in enumerate(tracks):
                        vid = str(t["videoId"])
                        artists = ", ".join(
                            a["name"] for a in (t.get("artists") or []) if a.get("name")
                        ) or "YouTube"
                        dur_sec = int(t.get("duration_seconds") or 210)
                        out.append({
                            "index": idx,
                            "id": vid,
                            "url": f"https://www.youtube.com/watch?v={vid}",
                            "title": str(t.get("title") or "Unknown"),
                            "artist": artists,
                            "duration_ms": dur_sec * 1000,
                            "lyric_mode": "pending",
                        })
                    return out
            except Exception as exc:
                logger.debug("Fast ytmusicapi sync fallback to yt-dlp: %s", exc)

        from lyricwalld.playlist import fetch_playlist, parse_playlist_entries
        raw = fetch_playlist(source)
        entries = parse_playlist_entries(raw)
        return [
            {
                "index": idx,
                "id": (entry.get("id") or ""),
                "url": entry.get("url") or (f"https://www.youtube.com/watch?v={entry.get('id')}" if entry.get("id") else source),
                "title": entry.get("title", "Unknown"),
                "artist": entry.get("artist") or entry.get("uploader") or "YouTube",
                "duration_ms": int((entry.get("duration") or 200) * 1000),
                "lyric_mode": "pending",
            }
            for idx, entry in enumerate(entries)
        ]

    @staticmethod
    def _queue_signature(q: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
        return [
            (str(t.get("id") or ""), str(t.get("title") or ""), int(t.get("duration_ms") or 0))
            for t in q
        ]

    def _write_playlist_cache_atomic(self, source: str, q: list[dict[str, Any]]) -> None:
        try:
            cache_dir = get_cache_dir()
            cache_dir.mkdir(parents=True, exist_ok=True)
            slim_q = [
                {
                    "index": i,
                    "id": t.get("id", ""),
                    "url": t.get("url", ""),
                    "title": t.get("title", "Unknown"),
                    "artist": t.get("artist", "YouTube"),
                    "duration_ms": int(t.get("duration_ms") or 200000),
                    "lyric_mode": "pending",
                }
                for i, t in enumerate(q)
            ]
            tmp_file = cache_dir / "playlist_cache.json.tmp"
            final_file = cache_dir / "playlist_cache.json"
            tmp_file.write_text(
                json.dumps({"source": source, "queue": slim_q}, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(tmp_file, final_file)
        except Exception as exc:
            logger.debug("Failed to write playlist cache: %s", exc)

    def _hot_swap_queue(self, source: str, fresh_q: list[dict[str, Any]]) -> bool:
        """Seamlessly adapt active queue to playlist additions/removals/reorders without interrupting playback."""
        if not fresh_q:
            return False
        with self._lock:
            if self._playlist_source and self._playlist_source != source:
                return False
            if self.queue and self._queue_signature(self.queue) == self._queue_signature(fresh_q):
                return False

            self._write_playlist_cache_atomic(source, fresh_q)
            n = len(fresh_q)

            if not self.queue:
                self.queue = [dict(item, index=i, lyric_mode="pending") for i, item in enumerate(fresh_q)]
                self.queue_rev += 1
                return self._activate_track(0)

            old_by_id = {str(t.get("id")): t for t in self.queue if t.get("id")}
            cur_track = self.queue[self.current_index] if 0 <= self.current_index < len(self.queue) else {}
            cur_vid = str(cur_track.get("id") or "")

            new_queue: list[dict[str, Any]] = []
            new_cur_idx = -1
            for i, item in enumerate(fresh_q):
                vid = str(item.get("id") or "")
                merged = dict(item, index=i, lyric_mode="pending")
                old_match = old_by_id.get(vid)
                if old_match and old_match.get("original_lines"):
                    merged["original_lines"] = old_match["original_lines"]
                    merged["romanized_lines"] = old_match.get("romanized_lines") or old_match["original_lines"]
                    merged["lyric_mode"] = old_match.get("lyric_mode", "synced")
                new_queue.append(merged)
                if vid and vid == cur_vid and new_cur_idx == -1:
                    new_cur_idx = i

            self.queue = new_queue
            self.queue_rev += 1

            if new_cur_idx >= 0:
                # Current song is still in playlist -> keep playing uninterrupted and shift 3-slot window
                self.current_index = new_cur_idx
                self._track_generation += 1
                gen = self._track_generation
                self._evict_outside_window(new_cur_idx)
                if n > 1:
                    nxt_idx = (new_cur_idx + 1) % n
                    prv_idx = (new_cur_idx - 1) % n
                    threading.Thread(target=self._prepare_neighbor_slot, args=(nxt_idx, gen), daemon=True).start()
                    if prv_idx != nxt_idx:
                        threading.Thread(target=self._prepare_neighbor_slot, args=(prv_idx, gen), daemon=True).start()
                logger.info("Auto-adapted playlist (%d tracks); kept active track at index %d.", n, new_cur_idx)
                return True

            # Active track was deleted from playlist -> smoothly transition to same position
            fallback_idx = min(self.current_index, n - 1)
            logger.info("Active track removed from playlist; advancing to index %d/%d.", fallback_idx, n)
            return self._activate_track(fallback_idx)

    def _sync_playlist_in_background(self, source: str) -> None:
        if not source or self._sync_in_progress:
            return
        self._sync_in_progress = True
        try:
            fresh_q = self._fetch_playlist_queue_fast(source)
            if fresh_q:
                self._hot_swap_queue(source, fresh_q)
        except Exception as exc:
            logger.debug("Background playlist sync skipped: %s", exc)
        finally:
            self._sync_in_progress = False

    def _playlist_auto_sync_loop(self) -> None:
        """Periodically re-validates playlist order in background every 10 minutes (~0% CPU)."""
        while True:
            time.sleep(600)
            src = self._playlist_source
            if src:
                self._sync_playlist_in_background(src)

    def load_playlist(self, source: str) -> bool:
        self.last_error = ""
        self._playlist_source = source
        try:
            save_config({"last_playlist_url": source})
        except Exception:
            pass

        cache_file = get_cache_dir() / "playlist_cache.json"
        cached_queue = None
        if cache_file.exists():
            try:
                cdata = json.loads(cache_file.read_text(encoding="utf-8"))
                if cdata.get("source") == source and cdata.get("queue"):
                    cached_queue = cdata["queue"]
            except Exception:
                pass

        if cached_queue:
            with self._lock:
                self.queue = [dict(item, index=i, lyric_mode="pending") for i, item in enumerate(cached_queue)]
                self.queue_rev += 1
            started = self._activate_track(0)
            # Stale-While-Revalidate: silently check YouTube Music in background for any new/reordered songs
            threading.Thread(target=self._sync_playlist_in_background, args=(source,), daemon=True).start()
            return started

        fresh_q: list[dict[str, Any]] = []
        if source and ("youtube.com" in source or "youtu.be" in source or "http" in source):
            try:
                fresh_q = self._fetch_playlist_queue_fast(source)
            except Exception as exc:
                self.last_error = f"Playlist fetch failed ({exc}); using secondary fallback."

        if not fresh_q:
            self.load_fallback_track()
            return True

        with self._lock:
            self.queue = [dict(item, index=i, lyric_mode="pending") for i, item in enumerate(fresh_q)]
            self.queue_rev += 1
        self._write_playlist_cache_atomic(source, self.queue)
        return self._activate_track(0)

    def play_index(self, index: int) -> bool:
        return self._activate_track(int(index))

    def resolve_all(self) -> bool:
        resolved_count = 0
        for idx, track in enumerate(self.queue):
            self._resolve_track_lyrics(track, force=True)
            if track.get("original_lines"):
                resolved_count += 1
            if idx == self.current_index:
                self.current_lines = self._format_lines_for_script(track)
                if not self.current_lines:
                    self.current_lines = [
                        {"t": 0.0, "text": track.get("title", "Unknown Track")},
                        {"t": 5.0, "text": f"No lyrics or YouTube captions available ({track.get('artist', 'YouTube')})"},
                    ]
        self.last_error = f"Resolved lyrics/captions for {resolved_count}/{len(self.queue)} tracks."
        return True

    def set_romanizer(self, backend: str) -> bool:
        self.romanizer_backend = backend
        return True
