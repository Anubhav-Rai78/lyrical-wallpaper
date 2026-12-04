"""Hinglish-first Indic romanizer with clean ASCII fallback."""
from __future__ import annotations

from lyricwalld.romanize.base import BaseRomanizer
from lyricwalld.romanize.basic import BasicRomanizer


class IndicRomanizer(BaseRomanizer):
    def __init__(self) -> None:
        self.hinglish = BasicRomanizer()

    def romanize(self, text: str) -> str:
        return self.hinglish.romanize(text)
