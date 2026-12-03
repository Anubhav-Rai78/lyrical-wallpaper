"""Lightweight rule-based Devanagari/Gurmukhi romanizer."""
from __future__ import annotations

import re
from lyricwalld.romanize.base import BaseRomanizer

DEVA_TO_LATIN = {
    'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo', 'ऋ': 'ri',
    'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au', 'अं': 'am', 'अः': 'ah',
    'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'n',
    'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'n',
    'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
    'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
    'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm',
    'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh',
    'ष': 'sh', 'स': 's', 'ह': 'h',
    'ा': 'aa', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'ृ': 'ri',
    'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au', 'ं': 'n', 'ः': 'h', '्': '',
}

class BasicRomanizer(BaseRomanizer):
    def romanize(self, text: str) -> str:
        if not text:
            return ""
        # Check if text contains Devanagari or Gurmukhi
        if not re.search(r"[\u0900-\u097F\u0A00-\u0A7F]", text):
            return text
            
        out = []
        for char in text:
            if char in DEVA_TO_LATIN:
                out.append(DEVA_TO_LATIN[char])
            else:
                out.append(char)
        romanized = "".join(out)
        # Clean up spacing / schwa cleanup for song style
        romanized = re.sub(r"\s+", " ", romanized).strip()
        return romanized

