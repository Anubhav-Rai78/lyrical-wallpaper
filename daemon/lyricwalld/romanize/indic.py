"""Optional IndicXlit / aksharamukha romanizer wrapper."""
from __future__ import annotations

from lyricwalld.romanize.base import BaseRomanizer
from lyricwalld.romanize.basic import BasicRomanizer

class IndicRomanizer(BaseRomanizer):
    def __init__(self) -> None:
        self.fallback = BasicRomanizer()

    def romanize(self, text: str) -> str:
        # If aksharamukha or indic_transliteration available and compatible, use it, else fallback
        try:
            # Try importing aksharamukha if Python version supports it
            from aksharamukha import transliterate
            res = transliterate.process('Devanagari', 'IAST', text)
            if res:
                return res
        except Exception:
            pass
        return self.fallback.romanize(text)

