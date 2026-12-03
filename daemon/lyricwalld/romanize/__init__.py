"""Script detection and romanization engines."""
from __future__ import annotations

import re
from lyricwalld.romanize.basic import BasicRomanizer

_romanizer = BasicRomanizer()

def romanize_text(text: str) -> str:
    return _romanizer.romanize(text)

