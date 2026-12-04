"""Natural Hinglish & Punjabi (Devanagari/Gurmukhi) syllable-aware romanizer."""
from __future__ import annotations

import re
import unicodedata
from lyricwalld.romanize.base import BaseRomanizer

# Independent vowels -> natural Hinglish
DEVA_INDEPENDENT_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ऑ": "o", "ऍ": "e",
}

# Matras (dependent vowel signs) -> natural Hinglish
DEVA_MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ॉ": "o", "ॅ": "e",
}

# Consonants (including precomposed Nukta codepoints)
DEVA_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n", "ऩ": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ऱ": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    # Nukta variants
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z",
    "ड़": "r", "ढ़": "rh", "फ़": "f", "य़": "y",
}

# Base + combining nukta (\u093c) pairs
NUKTA_PAIRS = {
    "क": "q", "ख": "kh", "ग": "gh", "ज": "z",
    "ड": "r", "ढ": "rh", "फ": "f", "य": "y",
}

GURMUKHI_MAP = {
    "ਅ": "a", "ਆ": "aa", "ਇ": "i", "ਈ": "i", "ਉ": "u", "ਊ": "u",
    "ਏ": "e", "ਐ": "ai", "ਓ": "o", "ਔ": "au",
    "ਕ": "k", "ਖ": "kh", "ਗ": "g", "ਘ": "gh", "ਙ": "ng",
    "ਚ": "ch", "ਛ": "chh", "ਜ": "j", "ਝ": "jh", "ਞ": "ny",
    "ਟ": "t", "ਠ": "th", "ਡ": "d", "ਢ": "dh", "ਣ": "n",
    "ਤ": "t", "ਥ": "th", "ਦ": "d", "ਧ": "dh", "ਨ": "n",
    "ਪ": "p", "ਫ": "ph", "ਬ": "b", "ਭ": "bh", "ਮ": "m",
    "ਯ": "y", "ਰ": "r", "ਲ": "l", "ਵ": "v", "ਸ਼": "sh", "ਸ": "s", "ਹ": "h",
    "ਖ਼": "kh", "ਗ਼": "gh", "ਜ਼": "z", "ਫ਼": "f", "ਲ਼": "l",
    "ਾ": "a", "ਿ": "i", "ੀ": "i", "ੁ": "u", "ੂ": "u",
    "ੇ": "e", "ੈ": "ai", "ੋ": "o", "ੌ": "au", "ੰ": "n", "ਂ": "n", "੍": "", "ੱ": "",
}

COMMON_WORD_FIXES = {
    "main": "main",
    "mein": "mein",
    "hain": "hain",
    "hai": "hai",
    "nahin": "nahi",
    "nahi": "nahi",
    "kahan": "kahan",
    "yahan": "yahan",
    "wahan": "wahan",
    "jahan": "jahan",
    "aankhon": "aankhon",
    "aankhen": "aankhen",
    "aaj": "aaj",
    "raat": "raat",
    "baat": "baat",
    "saath": "saath",
    "haath": "haath",
    "pyaar": "pyaar",
    "yaar": "yaar",
    "jaan": "jaan",
    "chaand": "chaand",
    "shaam": "shaam",
    "naam": "naam",
    "kaam": "kaam",
    "kya": "kya",
    "kyon": "kyun",
    "kyun": "kyun",
    "mujhe": "mujhe",
    "tujhe": "tujhe",
    "tumhe": "tumhe",
    "hum": "hum",
    "tum": "tum",
}

VIRAMA = "्"
NUKTA = "\u093c"
NASALS = {"ं", "ँ"}
VISARGA = "ः"


def _romanize_deva_word(word: str) -> str:
    # Normalize NFC first, then parse syllable clusters
    w = unicodedata.normalize("NFC", word)
    n = len(w)
    i = 0
    tokens: list[tuple[str, bool]] = []  # (roman_chunk, ends_with_inherent_a)

    while i < n:
        ch = w[i]

        if ch in DEVA_INDEPENDENT_VOWELS:
            v = DEVA_INDEPENDENT_VOWELS[ch]
            i += 1
            if i < n and w[i] in NASALS:
                v += "n"
                i += 1
            tokens.append((v, False))
            continue

        if ch in DEVA_CONSONANTS:
            cons = DEVA_CONSONANTS[ch]
            i += 1
            # Handle explicit combining nukta if not already precomposed
            if i < n and w[i] == NUKTA:
                cons = NUKTA_PAIRS.get(ch, cons)
                i += 1

            # Check following modifier: virama, matra, or inherent 'a'
            if i < n and w[i] == VIRAMA:
                i += 1
                tokens.append((cons, False))
            elif i < n and w[i] in DEVA_MATRAS:
                matra = DEVA_MATRAS[w[i]]
                i += 1
                if i < n and w[i] in NASALS:
                    matra += "n"
                    i += 1
                tokens.append((cons + matra, False))
            else:
                has_nasal = False
                if i < n and w[i] in NASALS:
                    has_nasal = True
                    i += 1
                elif i < n and w[i] == VISARGA:
                    i += 1
                    tokens.append((cons + "ah", False))
                    continue
                tokens.append((cons + ("an" if has_nasal else "a"), not has_nasal))
            continue

        if ch in NASALS:
            tokens.append(("n", False))
            i += 1
            continue

        if ch in ("।", "॥"):
            tokens.append((".", False))
            i += 1
            continue

        # Digits or punctuation inside word
        if "\u0966" <= ch <= "\u096f":
            tokens.append((str(ord(ch) - 0x0966), False))
        elif not ("\u0900" <= ch <= "\u097f"):
            tokens.append((ch, False))
        i += 1

    # Hindi schwa deletion: drop trailing inherent 'a' on multi-syllable words
    # (unless preceded by a conjunct/cluster like 'krishna', 'priya', 'kya')
    if len(tokens) >= 2 and tokens[-1][1]:
        last_chunk = tokens[-1][0]
        prev_chunk = tokens[-2][0]
        prev_is_bare_consonant = not prev_chunk.endswith(("a", "e", "i", "o", "u", "n"))
        if not prev_is_bare_consonant and last_chunk.endswith("a"):
            tokens[-1] = (last_chunk[:-1], False)

    # Also drop medial schwa in 3+ syllable CV-CV-CVC words (e.g., 'fursat', 'dhadkan')
    if len(tokens) >= 3:
        for idx in range(1, len(tokens) - 1):
            chunk, is_inherent = tokens[idx]
            if is_inherent and chunk.endswith("a") and len(chunk) >= 2:
                prev_c = tokens[idx - 1][0]
                next_c = tokens[idx + 1][0]
                if prev_c[-1:] in "aeiou" and next_c[:1] not in "aeiou":
                    tokens[idx] = (chunk[:-1], False)

    result = "".join(t[0] for t in tokens)
    return COMMON_WORD_FIXES.get(result, result)


def _romanize_gurmukhi_word(word: str) -> str:
    w = unicodedata.normalize("NFC", word)
    out: list[str] = []
    n = len(w)
    i = 0
    while i < n:
        ch = w[i]
        if ch in GURMUKHI_MAP:
            val = GURMUKHI_MAP[ch]
            out.append(val)
            # Add inherent 'a' after consonant if not followed by matra/virama/end
            is_cons = ch in "ਕਖਗਘਙਚਛਜਝਞਟਠਡਢਣਤਥਦਧਨਪਫਬਭਮਯਰਲਵਸ਼ਸਹਖ਼ਗ਼ਜ਼ਫ਼ਲ਼"
            nxt = w[i + 1] if i + 1 < n else ""
            if is_cons and nxt and nxt not in "ਾਿੀੁੂੇੈੋੌ੍ੰਂੱ" and i + 1 < n - 1:
                out.append("a")
        elif not ("\u0a00" <= ch <= "\u0a7f"):
            out.append(ch)
        i += 1
    return "".join(out)


class BasicRomanizer(BaseRomanizer):
    def romanize(self, text: str) -> str:
        if not text:
            return ""
        if not re.search(r"[\u0900-\u097F\u0A00-\u0A7F]", text):
            return text

        parts = re.split(r"(\s+)", text)
        converted: list[str] = []
        for part in parts:
            if not part or part.isspace():
                converted.append(part)
            elif re.search(r"[\u0900-\u097F]", part):
                converted.append(_romanize_deva_word(part))
            elif re.search(r"[\u0A00-\u0A7F]", part):
                converted.append(_romanize_gurmukhi_word(part))
            else:
                converted.append(part)

        romanized = "".join(converted)
        # Strip any residual combining marks/diacritics so output is pure clean ASCII
        romanized = unicodedata.normalize("NFKD", romanized).encode("ascii", "ignore").decode("ascii")
        romanized = re.sub(r"\s+", " ", romanized).strip()
        return romanized
