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
            return {}
    return {}

def load_wallpaper_config() -> dict[str, Any]:
    cfg_dir = get_config_dir()
    wp_file = cfg_dir / "wallpaper.json"
    default_cfg = {
        "imagePath": "/home/anubhav/Pictures/Camera/white border.png",
        "fillMode": "preserveAspectCrop",
        "lyricZone": {"x": 0.20, "y": 0.15, "width": 0.60, "height": 0.70},
        "leftStrip": {"x": 0.0, "y": 0.0, "width": 0.15, "height": 1.0, "style": "equalizer"},
        "rightStrip": {"x": 0.85, "y": 0.0, "width": 0.15, "height": 1.0, "style": "ticker"},
        "fontFamily": "Inter",
        "state": "LIVE",
        "privacyMode": False,
        "pauseOnBattery": True,
        "pauseOnFullscreen": True
    }
    if wp_file.exists():
        try:
            data = json.loads(wp_file.read_text(encoding="utf-8"))
            default_cfg.update(data)
        except Exception:
            pass
    else:
        try:
            cfg_dir.mkdir(parents=True, exist_ok=True)
            wp_file.write_text(json.dumps(default_cfg, indent=2), encoding="utf-8")
        except Exception:
            pass
    return default_cfg


