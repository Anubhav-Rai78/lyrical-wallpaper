"""Disk-backed JSON lyrics cache with negative caching and TTL."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from lyricwalld.config import get_cache_dir

def get_cache_path(video_id: str) -> Path:
    cache_dir = get_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in video_id)
    return cache_dir / f"{safe_id}.json"

def load_cache(video_id: str, ttl_hours: int = 24, force: bool = False) -> dict[str, Any] | None:
    if not video_id or force:
        return None
    path = get_cache_path(video_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        fetched_at = data.get("fetched_at", 0)
        status = data.get("status", "nothing")
        age_hours = (time.time() - fetched_at) / 3600.0
        
        # If negative cache (nothing), check TTL
        if status == "nothing" and age_hours > ttl_hours:
            return None
        return data
    except Exception:
        return None

def save_cache(video_id: str, record: dict[str, Any]) -> None:
    if not video_id:
        return
    # Do not negative-cache if status is nothing due to network error / timeout (indicated by error flag or missing fetch)
    if record.get("status") == "nothing" and record.get("network_error", False):
        return
    path = get_cache_path(video_id)
    record["fetched_at"] = time.time()
    try:
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


