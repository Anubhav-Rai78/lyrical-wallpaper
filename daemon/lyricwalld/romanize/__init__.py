"""Script detection and romanization engines."""
from __future__ import annotations

import re
from lyricwalld.config import load_config
from lyricwalld.romanize.basic import BasicRomanizer
from lyricwalld.romanize.indic import IndicRomanizer

def get_romanizer():
    cfg = load_config()
    choice = cfg.get("romanizer", "auto").lower()
    if choice in ("indicxlit", "indic", "aksharamukha"):
        return IndicRomanizer()
    return BasicRomanizer()

def romanize_text(text: str) -> str:
    return get_romanizer().romanize(text)
