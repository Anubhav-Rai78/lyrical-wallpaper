"""O(1) 3-slot sliding-window playback engine ({prev, curr, next}) with monotonic clock and O(log L) sync."""
from __future__ import annotations

import asyncio
import bisect
import gc
import time
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(slots=True, frozen=True)
class TrackSlot:
    index: int
    video_id: str
    title: str
    artist: str
    duration: float
    timestamps: tuple[float, ...]
    lines: tuple[str, ...]
    synced: bool


class SlidingWindowEngine:
    """Keeps at most 3 tracks in memory: {(i-1)%N, i, (i+1)%N}."""

    def __init__(self, resolver_fn: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self._resolver_fn = resolver_fn
        self.playlist: list[dict[str, Any]] = []
        self.slots: dict[int, TrackSlot] = {}
        self.current_index: int = 0
        self.auto_next: bool = True
        self.playing: bool = False

        self._base_pos: float = 0.0
        self._anchor_mono: float = time.monotonic()
        self._generation: int = 0
        self._state_event = asyncio.Event()
        self._prefetch_task: asyncio.Task[None] | None = None

    def set_playlist(self, entries: list[dict[str, Any]], start_index: int = 0, autoplay: bool = True) -> None:
        # Store only lightweight metadata (~150 bytes/song) for the full queue
        self.playlist = [
            {
                "id": e.get("id") or "",
                "title": e.get("title") or "Unknown",
                "artist": e.get("artist") or "",
                "duration": float(e.get("duration") or 0.0),
                "url": e.get("url") or "",
            }
            for e in entries
            if e.get("id")
        ]
        self.slots.clear()
        gc.collect()
        self.current_index = start_index % len(self.playlist) if self.playlist else 0
        self.playing = autoplay and bool(self.playlist)
        self._base_pos = 0.0
        self._anchor_mono = time.monotonic()
        self._generation += 1
        self._evict_outside_window()
        self._state_event.set()

    def _window_indices(self, center: int) -> set[int]:
        n = len(self.playlist)
        if n == 0:
            return set()
        if n == 1:
            return {0}
        if n == 2:
            return {0, 1}
        return {(center - 1) % n, center % n, (center + 1) % n}

    def _evict_outside_window(self) -> None:
        keep = self._window_indices(self.current_index)
        evicted = [k for k in self.slots if k not in keep]
        for k in evicted:
            del self.slots[k]

    def _build_slot(self, idx: int) -> TrackSlot | None:
        n = len(self.playlist)
        if n == 0:
            return None
        idx %= n
        if idx in self.slots:
            return self.slots[idx]

        meta = self.playlist[idx]
        rec = self._resolver_fn(meta)
        raw_lines = rec.get("lines") or []
        ts_list: list[float] = []
        txt_list: list[str] = []
        for ln in raw_lines:
            txt = str(ln.get("text") or "").strip()
            if not txt:
                continue
            t_val = float(ln.get("t") or 0.0)
            if ts_list and t_val < ts_list[-1]:
                t_val = ts_list[-1] + 0.05
            ts_list.append(t_val)
            txt_list.append(txt)

        last_t = ts_list[-1] if ts_list else 0.0
        meta_dur = float(meta.get("duration") or 0.0)
        eff_dur = max(meta_dur, last_t + 2.5) if (meta_dur > 0 or last_t > 0) else 180.0

        slot = TrackSlot(
            index=idx,
            video_id=meta["id"],
            title=str(rec.get("title") or meta["title"]),
            artist=str(rec.get("artist") or meta["artist"]),
            duration=eff_dur,
            timestamps=tuple(ts_list),
            lines=tuple(txt_list),
            synced=bool(rec.get("synced", False)),
        )
        if idx in self._window_indices(self.current_index):
            self.slots[idx] = slot
        return slot

    def position(self) -> float:
        if not self.playing:
            return self._base_pos
        return self._base_pos + (time.monotonic() - self._anchor_mono)

    def play(self) -> None:
        if not self.playing:
            self._anchor_mono = time.monotonic()
            self.playing = True
            self._state_event.set()

    def pause(self) -> None:
        if self.playing:
            self._base_pos = self.position()
            self.playing = False
            self._state_event.set()

    def seek(self, pos_sec: float) -> None:
        self._base_pos = max(0.0, float(pos_sec))
        self._anchor_mono = time.monotonic()
        self._state_event.set()

    def jump_to(self, index: int) -> TrackSlot | None:
        n = len(self.playlist)
        if n == 0:
            return None
        self.current_index = index % n
        self._base_pos = 0.0
        self._anchor_mono = time.monotonic()
        self._generation += 1
        self._evict_outside_window()
        slot = self._build_slot(self.current_index)
        self._state_event.set()
        return slot

    def next_track(self) -> TrackSlot | None:
        return self.jump_to(self.current_index + 1)

    def prev_track(self) -> TrackSlot | None:
        return self.jump_to(self.current_index - 1)

    def active_line_index(self, slot: TrackSlot, pos: float) -> int:
        if not slot.timestamps:
            return -1
        idx = bisect.bisect_right(slot.timestamps, pos) - 1
        return max(0, idx)

    def next_wakeup_delay(self, slot: TrackSlot | None) -> float:
        if not self.playing or slot is None:
            return 2.0
        pos = self.position()
        rem_track = max(0.02, slot.duration - pos)
        if not slot.timestamps:
            return min(rem_track, 1.0)
        nxt_idx = bisect.bisect_right(slot.timestamps, pos)
        if nxt_idx < len(slot.timestamps):
            rem_line = max(0.02, slot.timestamps[nxt_idx] - pos)
            return min(rem_track, rem_line)
        return rem_track

    async def prefetch_neighbor_after_delay(self, gen: int, delay: float = 1.0) -> None:
        await asyncio.sleep(delay)
        if gen != self._generation or len(self.playlist) <= 1:
            return
        nxt = (self.current_index + 1) % len(self.playlist)
        if nxt not in self.slots:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._build_slot, nxt)
        self._evict_outside_window()

    def schedule_next_prefetch(self) -> None:
        if self._prefetch_task and not self._prefetch_task.done():
            self._prefetch_task.cancel()
        if len(self.playlist) > 1:
            self._prefetch_task = asyncio.create_task(
                self.prefetch_neighbor_after_delay(self._generation, delay=1.0)
            )
