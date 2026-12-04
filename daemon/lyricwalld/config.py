"""Configuration paths and defaults for lyricwalld."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

def get_config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "lyricwall"

def get_cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "lyricwall"

def get_data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "lyricwall"

def get_runtime_dir() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        p = Path(runtime) / "lyricwall"
    else:
        uid = os.getuid() if hasattr(os, "getuid") else 1000
        p = Path(f"/tmp/lyricwall-{uid}")
    try:
        p.mkdir(parents=True, exist_ok=True)
        os.chmod(p, 0o700)
    except Exception:
        pass
    return p

def load_config() -> dict[str, Any]:
    cfg_dir = get_config_dir()
    cfg_file = cfg_dir / "config.toml"
    config = {
        "providers": ["lrclib", "syncedlyrics", "ytcaptions"],
        "timeout_seconds": 4,
        "polite_delay_seconds": 1.0,
        "negative_ttl_hours": 24,
    }
    if cfg_file.exists():
        try:
            import tomllib
            with open(cfg_file, "rb") as f:
                user_cfg = tomllib.load(f)
                config.update(user_cfg)
        except Exception:
            pass
    json_cfg = cfg_dir / "config.json"
    if json_cfg.exists():
        try:
            user_cfg = json.loads(json_cfg.read_text(encoding="utf-8"))
            config.update(user_cfg)
        except Exception:
            pass
    return config

def load_overrides() -> dict[str, dict[str, str]]:
    cfg_dir = get_config_dir()
    overrides_file = cfg_dir / "overrides.json"
    if overrides_file.exists():
        try:
            return json.loads(overrides_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    cfg_dir = get_config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    json_cfg = cfg_dir / "config.json"
    config = load_config()
    config.update(updates)
    try:
        json_cfg.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return config
