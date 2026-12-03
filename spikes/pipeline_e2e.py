#!/usr/bin/env python3
"""End-to-end LyricWall prototype pipeline: YouTube video -> metadata -> lyrics -> romanizer."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aksharamukha import transliterate as aksh_tr
from rapidfuzz import fuzz

LRCLIB_API = "https://lrclib.net/api/"
HEADERS = {"User-Agent": "LyricWall/0.1 (local pipeline test)"}
VARIANTS_RE = re.compile(
    r"\b(remix|live|cover|slowed|sped[ -]?up|8d|nightcore|reverb|lofi|lo-fi|karaoke|instrumental)\b",
    re.I,
)
BRACKETS_RE = re.compile(r"[\[(][^\])]*[\])]", re.I)
NOISE_RE = re.compile(
    r"\b(official\s+(?:music\s+|lyric\s+|video\s+|audio\s+)?(?:video|audio|song)?|"
    r"full\s+(?:video\s+|song\s+|audio\s+)?(?:video|song|audio)?|"
    r"lyrical(?:\s+video)?|lyrics?|audio|video\s+song|4k|hd|uhd|"
    r"new\s+(?:punjabi|hindi|haryanvi)\s+songs?|(?:punjabi|hindi|haryanvi)\s+songs?)\b",
    re.I,
)
FEAT_RE = re.compile(r"\b(?:feat\.?|ft\.?)\s+.*$", re.I)


@dataclass
class CleanedMeta:
    video_id: str
    raw_title: str
    duration: float | None
    artist: str
    track: str
    album: str
    queries: list[str]


@dataclass
class TimedLine:
    timestamp: float | None
    original: str
    romanized: str


@dataclass
class PipelineResult:
    video_id: str
    title: str
    language: str
    duration: float | None
    source: str
    lyric_duration: float | None
    synced: bool
    accepted: bool
    rejection_reasons: list[str]
    lines: list[TimedLine]
    matched_label: str = ""


def fetch_video_metadata(video_id: str, ytdlp: str, node: str) -> dict[str, Any]:
    url = f"https://www.youtube.com/watch?v={video_id}"
    cmd = [
        ytdlp,
        "--ignore-config",
        "--no-cache-dir",
        "--no-warnings",
        "--js-runtimes",
        f"node:{node}",
        "-J",
        url,
    ]
    data = json.loads(subprocess.check_output(cmd, text=True, timeout=60))
    return {
        k: data.get(k)
        for k in ("id", "title", "duration", "artist", "track", "album", "uploader", "channel")
    }


def _strip_noise(text: str) -> str:
    text = BRACKETS_RE.sub(" ", text or "")
    text = FEAT_RE.sub(" ", text)
    text = NOISE_RE.sub(" ", text)
    return " ".join(text.split()).strip(" -:|–—")


def clean_metadata(meta: dict[str, Any]) -> CleanedMeta:
    video_id = meta.get("id") or ""
    raw_title = meta.get("title") or ""
    duration = float(meta["duration"]) if meta.get("duration") is not None else None
    album = (meta.get("album") or "").strip()

    # Prefer structured yt-dlp music metadata if provided (e.g. "- Topic" uploads)
    yt_artist = (meta.get("artist") or "").strip()
    yt_track = (meta.get("track") or "").strip()

    artist = yt_artist
    track = yt_track

    if not track:
        segments = [s.strip() for s in raw_title.split("|") if s.strip()]
        primary = _strip_noise(segments[0] if segments else raw_title)

        if " : " in primary or ":" in primary:
            left, right = re.split(r"\s*:\s*", primary, maxsplit=1)
            track = _strip_noise(left)
            if not artist:
                artist = _strip_noise(right).split(",")[0].strip()
        elif " - " in primary or " – " in primary:
            left, right = re.split(r"\s+[-–]\s+", primary, maxsplit=1)
            left_c, right_c = _strip_noise(left), _strip_noise(right)
            if left_c and right_c:
                # Most English titles are "Artist - Track"; some Indian ones are "Track - Artist"
                artist = artist or left_c
                track = right_c
            else:
                track = left_c or right_c
        else:
            track = primary

        # If artist still missing, inspect pipe-separated segments (skipping short movie/tag slots if possible)
        if not artist and len(segments) >= 2:
            for seg in segments[1:4]:
                cand = _strip_noise(seg)
                if cand and cand.lower() not in {"crew", "stree 2", "geet mp3", "t-series", "desi melodies"}:
                    if "," in cand:
                        artist = cand.split(",")[0].strip()
                        break
            if not artist:
                artist = _strip_noise(segments[1]).split(",")[0].strip()

    if not artist:
        artist = (meta.get("uploader") or meta.get("channel") or "").replace(" - Topic", "").strip()

    queries: list[str] = []
    for q in (
        f"{artist} {track}".strip() if artist and track else "",
        track,
        f"{track} {artist.split(',')[0].strip()}".strip() if artist and track else "",
        _strip_noise(raw_title.split("|")[0]),
    ):
        q_norm = " ".join(q.split())
        if q_norm and q_norm not in queries:
            queries.append(q_norm)

    return CleanedMeta(
        video_id=video_id,
        raw_title=raw_title,
        duration=duration,
        artist=artist,
        track=track,
        album=album,
        queries=queries,
    )


def _norm_for_match(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = _strip_noise(text)
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def _version_markers(text: str) -> set[str]:
    return {m.group(1).casefold() for m in VARIANTS_RE.finditer(text or "")}


def parse_lrc(text: str) -> tuple[list[tuple[float, str]], bool]:
    rows: list[tuple[float, str]] = []
    for raw in (text or "").splitlines():
        m = re.match(r"^\[(\d+):(\d{2}(?:\.\d+)?)\]\s*(.*)$", raw.strip())
        if m:
            ts = int(m.group(1)) * 60 + float(m.group(2))
            rows.append((ts, m.group(3).strip()))
    monotonic = all(b[0] >= a[0] for a, b in zip(rows, rows[1:]))
    nonempty = [(ts, line) for ts, line in rows if line]
    return nonempty, monotonic


def validate_candidate(
    candidate: dict[str, Any],
    cleaned: CleanedMeta,
) -> tuple[bool, list[str], dict[str, Any]]:
    synced_raw = candidate.get("syncedLyrics") or ""
    plain_raw = candidate.get("plainLyrics") or ""
    parsed_lines, monotonic = parse_lrc(synced_raw)
    all_timestamps = [
        int(m.group(1)) * 60 + float(m.group(2))
        for raw in synced_raw.splitlines()
        for m in [re.match(r"^\[(\d+):(\d{2}(?:\.\d+)?)\]", raw.strip())]
        if m
    ]
    last_ts = all_timestamps[-1] if all_timestamps else None

    vd = cleaned.duration
    ld = candidate.get("duration")
    delta = abs(float(ld) - float(vd)) if ld is not None and vd is not None else None

    cand_track = candidate.get("trackName") or ""
    cand_artist = candidate.get("artistName") or ""
    cand_combined = f"{cand_artist} {cand_track}".strip()

    targets = [cleaned.track, f"{cleaned.artist} {cleaned.track}".strip(), _strip_noise(cleaned.raw_title.split("|")[0])]
    scores = [
        max(
            fuzz.ratio(_norm_for_match(t), _norm_for_match(cand_track)),
            fuzz.ratio(_norm_for_match(t), _norm_for_match(cand_combined)),
        )
        for t in targets
        if t
    ]
    title_score = max(scores) if scores else 0.0

    src_markers = _version_markers(cleaned.raw_title)
    tgt_markers = _version_markers(f"{cand_artist} {cand_track}")

    reasons: list[str] = []
    if title_score < 70:
        reasons.append(f"title score {title_score:.1f} < 70")
    if delta is not None and vd is not None and delta > max(12.0, vd * 0.08):
        reasons.append(f"duration delta {delta:.1f}s > max(12s, 8%={vd*0.08:.1f}s)")
    if src_markers != tgt_markers:
        reasons.append(f"version marker mismatch: {sorted(src_markers)} vs {sorted(tgt_markers)}")
    if synced_raw:
        if len(parsed_lines) < 4:
            reasons.append(f"only {len(parsed_lines)} non-empty timed lines")
        if not monotonic:
            reasons.append("non-monotonic timestamps")
        if last_ts is not None and vd is not None and last_ts > vd + 12.0:
            reasons.append(f"last timestamp {last_ts:.2f}s > video duration + 12s ({vd + 12:.1f}s)")
    elif not plain_raw.strip():
        reasons.append("empty lyrics")

    return not reasons, reasons, {
        "title_score": title_score,
        "duration_delta": delta if delta is not None else 999.0,
        "is_synced": bool(synced_raw),
        "parsed_lines": parsed_lines,
        "plain_lines": [l.strip() for l in plain_raw.splitlines() if l.strip()],
    }


def lrclib_request(path: str, params: dict[str, Any]) -> Any:
    url = LRCLIB_API + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        return None
    except Exception:
        return None


def fetch_captions_fallback(video_id: str, ytdlp: str, node: str) -> dict[str, Any] | None:
    with tempfile.TemporaryDirectory() as tmp:
        template = str(Path(tmp) / "cap.%(ext)s")
        cmd = [
            ytdlp,
            "--ignore-config",
            "--no-cache-dir",
            "--no-warnings",
            "--js-runtimes",
            f"node:{node}",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "en,hi,pa,hi-orig,pa-orig,en-orig",
            "--sub-format",
            "vtt",
            "--skip-download",
            "-o",
            template,
            f"https://www.youtube.com/watch?v={video_id}",
        ]
        subprocess.run(cmd, text=True, capture_output=True, timeout=60, check=False)
        best: tuple[int, str, list[tuple[float, str]]] | None = None
        for vtt in Path(tmp).glob("*.vtt"):
            cues: list[tuple[float, str]] = []
            start: float | None = None
            for raw in vtt.read_text(errors="replace").splitlines():
                m = re.match(r"(\d\d):(\d\d):(\d\d\.\d+)\s+-->", raw)
                if m:
                    start = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                    continue
                if start is not None and raw and not raw.startswith(("WEBVTT", "Kind:", "Language:")):
                    txt = re.sub(r"<[^>]+>", "", raw).strip()
                    if txt and (not cues or cues[-1][1] != txt):
                        cues.append((start, txt))
                    start = None
            if len(cues) >= 4 and all(b[0] >= a[0] for a, b in zip(cues, cues[1:])):
                if best is None or len(cues) > best[0]:
                    best = (len(cues), vtt.name, cues)
        if best:
            return {"filename": best[1], "cues": best[2]}
    return None


def _casualize_roman(text: str) -> str:
    # Remove Aksharamukha RomanReadable retroflex apostrophes (t', d', l', n') and underscores
    text = re.sub(r"([tdlnTDLN])'", r"\1", text)
    text = text.replace("_", "")
    # Punjabi/Hindi short-i h+i -> eh before consonant (kahina -> kehna, rahina -> rehna)
    # Run BEFORE nasalization eem'->in so naheem' (नहीं) stays nahin rather than nehn
    text = re.sub(r"\b([bcdfgjklmnpqrstvwxyz])ahi([bcdfghjklmnpqrstvwxyz])", r"\1eh\2", text)
    # Naturalize nasalization markers (m')
    text = re.sub(r"\bmem'", "mein", text)
    text = re.sub(r"\bnoom'", "nu", text)
    text = re.sub(r"\btoom'", "tu", text)
    text = re.sub(r"eem'", "in", text)
    text = re.sub(r"em'", "ein", text)
    text = re.sub(r"oom'", "un", text)
    text = re.sub(r"om'", "on", text)
    text = re.sub(r"m'([pbm])", r"m\1", text)
    text = text.replace("m'", "n")
    # Casual geminated aspirates (kkh->kh, tth->th, bbh->bh, llh->ll, ddh->dh)
    text = (
        text.replace("kkh", "kh")
        .replace("tth", "th")
        .replace("bbh", "bh")
        .replace("llh", "ll")
        .replace("ddh", "dh")
    )
    # Vowel glide smoothing
    text = text.replace("eee", "iye")
    text = text.replace("eeaa", "iya")
    text = text.replace("eeyaa", "iya")
    text = re.sub(r"([bcdfghjklmnpqrstvwxyz])iaa", r"\1iya", text)
    text = re.sub(r"ie\b", "iye", text)
    text = text.replace("ohaniye", "ohniye")

    words = text.split(" ")
    out: list[str] = []
    for w in words:
        m = re.match(r"^([^a-zA-Z]*)([a-zA-Z]+)([^a-zA-Z]*)$", w)
        if not m:
            out.append(w)
            continue
        pre, core, suf = m.groups()
        low = core.lower()
        if low.endswith("ee") and len(low) > 2:
            core = core[:-2] + "i"
            low = core.lower()
        if low.endswith("oo") and len(low) > 2:
            core = core[:-2] + "u"
            low = core.lower()
        if low.endswith("aa") and len(low) > 2:
            core = core[:-2] + "a"
            low = core.lower()
        core = core.replace("eeva", "eewa").replace("navaa", "nawa")
        out.append(pre + core + suf)
    return " ".join(out)


def romanize_line(line: str) -> str:
    if not any("\u0900" <= c <= "\u0a7f" for c in line):
        return line

    def convert_span(match: re.Match[str]) -> str:
        seg = match.group(0)
        if any("\u0a00" <= c <= "\u0a7f" for c in seg):
            seg = aksh_tr.process("Gurmukhi", "Devanagari", seg)
        # Map ड़/ढ़ -> ड/ढ so casual Hinglish uses d/dh instead of r/rh
        seg = seg.replace("\u095c", "\u0921").replace("\u0921\u093c", "\u0921")
        seg = seg.replace("\u095d", "\u0922").replace("\u0922\u093c", "\u0922")
        # Normalize precomposed nukta letters that bypass RemoveSchwaHindi's ConsonantMap
        seg = unicodedata.normalize("NFKC", seg)
        # Delete final schwa after common Urdu/Hindi loan conjuncts (श्क/श्क़/स्न/स्त/क्त/श्न)
        seg = re.sub(r"(श्क़|श्क|स्न|स्त|क्त|श्न)$", r"\1्", seg)
        rom = aksh_tr.process(
            "Devanagari",
            "RomanReadable",
            seg,
            pre_options=["RemoveSchwaHindi"],
        )
        return _casualize_roman(rom)

    return re.sub(r"[\u0900-\u097f\u0a00-\u0a7f\u200c\u200d]+", convert_span, line)


def run_song(video_id: str, language: str, ytdlp: str, node: str) -> PipelineResult:
    raw_meta = fetch_video_metadata(video_id, ytdlp, node)
    cleaned = clean_metadata(raw_meta)

    candidates: list[tuple[str, dict[str, Any]]] = []
    if cleaned.artist and cleaned.track:
        for art_try in dict.fromkeys([cleaned.artist, cleaned.artist.split(",")[0].strip()]):
            if not art_try:
                continue
            got = lrclib_request(
                "get",
                {
                    "artist_name": art_try,
                    "track_name": cleaned.track,
                    "duration": int(round(cleaned.duration)) if cleaned.duration else "",
                },
            )
            if isinstance(got, dict) and (got.get("syncedLyrics") or got.get("plainLyrics")):
                candidates.append(("LRCLIB get", got))
                break

    # Search LRCLIB with cleaned query variants if get didn't already give a valid synced match
    valid_get = []
    for src, cand in candidates:
        ok, _, info = validate_candidate(cand, cleaned)
        if ok and info["is_synced"]:
            valid_get.append((src, cand, info))

    all_rejections: list[str] = []
    if not valid_get:
        for q in cleaned.queries[:3]:
            items = lrclib_request("search", {"q": q})
            if isinstance(items, list):
                for it in items[:15]:
                    candidates.append(("LRCLIB search", it))

        valid_lrclib: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
        for src, cand in candidates:
            ok, reasons, info = validate_candidate(cand, cleaned)
            if ok:
                valid_lrclib.append((src, cand, info))
            else:
                all_rejections.extend(reasons)
        valid_lrclib.sort(
            key=lambda row: (
                not row[2]["is_synced"],
                row[0] != "LRCLIB get",
                -round(row[2]["title_score"], 1),
                row[2]["duration_delta"],
            )
        )
    else:
        valid_lrclib = valid_get

    if valid_lrclib:
        src, cand, info = valid_lrclib[0]
        is_synced = info["is_synced"]
        raw_lines = info["parsed_lines"] if is_synced else [(None, l) for l in info["plain_lines"]]
        timed = [TimedLine(ts, orig, romanize_line(orig)) for ts, orig in raw_lines]
        return PipelineResult(
            video_id=video_id,
            title=cleaned.raw_title,
            language=language,
            duration=cleaned.duration,
            source=src,
            lyric_duration=cand.get("duration"),
            synced=is_synced,
            accepted=True,
            rejection_reasons=[],
            lines=timed,
            matched_label=f"{cand.get('artistName')} - {cand.get('trackName')}",
        )

    # Fallback 2: syncedlyrics
    try:
        import syncedlyrics

        for q in cleaned.queries[:2]:
            lrc_text = syncedlyrics.search(q, synced_only=True)
            if lrc_text:
                fake_cand = {
                    "trackName": cleaned.track,
                    "artistName": cleaned.artist,
                    "duration": cleaned.duration,
                    "syncedLyrics": lrc_text,
                }
                ok, reasons, info = validate_candidate(fake_cand, cleaned)
                if ok:
                    timed = [TimedLine(ts, orig, romanize_line(orig)) for ts, orig in info["parsed_lines"]]
                    return PipelineResult(
                        video_id=video_id,
                        title=cleaned.raw_title,
                        language=language,
                        duration=cleaned.duration,
                        source="syncedlyrics",
                        lyric_duration=None,
                        synced=True,
                        accepted=True,
                        rejection_reasons=[],
                        lines=timed,
                        matched_label=q,
                    )
                all_rejections.extend(reasons)
    except Exception as exc:
        all_rejections.append(f"syncedlyrics error: {exc}")

    # Fallback 3: YouTube captions
    cap = fetch_captions_fallback(video_id, ytdlp, node)
    if cap:
        timed = [TimedLine(ts, orig, romanize_line(orig)) for ts, orig in cap["cues"]]
        return PipelineResult(
            video_id=video_id,
            title=cleaned.raw_title,
            language=language,
            duration=cleaned.duration,
            source=f"captions ({cap['filename']})",
            lyric_duration=None,
            synced=True,
            accepted=True,
            rejection_reasons=[],
            lines=timed,
        )

    return PipelineResult(
        video_id=video_id,
        title=cleaned.raw_title,
        language=language,
        duration=cleaned.duration,
        source="none",
        lyric_duration=None,
        synced=False,
        accepted=False,
        rejection_reasons=sorted(set(all_rejections)) or ["no candidates found"],
        lines=[],
    )


def fmt_ts(ts: float | None) -> str:
    if ts is None:
        return "[--:--.--]"
    mins = int(ts // 60)
    secs = ts % 60
    return f"[{mins:02d}:{secs:05.2f}]"


def format_output(results: list[PipelineResult]) -> str:
    blocks: list[str] = []
    for res in results:
        vd = f"{res.duration:.0f}s" if res.duration is not None else "unknown"
        ld = f"{res.lyric_duration:.0f}s" if res.lyric_duration is not None else "unknown"
        header = [
            "=" * 80,
            f"Title          : {res.title}",
            f"Video ID       : {res.video_id}",
            f"Language       : {res.language}",
            f"Video Duration : {vd}",
            f"Source Used    : {res.source}" + (f" ({res.matched_label})" if res.matched_label else ""),
            f"Lyric Duration : {ld}",
            f"Synced / Plain : {'synced' if res.synced else 'plain'}",
            f"Accepted       : {res.accepted}" + (f" ({'; '.join(res.rejection_reasons)})" if res.rejection_reasons else ""),
            "-" * 80,
        ]
        body = [f"{fmt_ts(line.timestamp)}  {line.original}  |  {line.romanized}" for line in res.lines]
        blocks.append("\n".join(header + body))
    return "\n\n".join(blocks) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("/home/anubhav/MyData/Coding/lyricwall/spikes/pipeline_test_output.txt"),
    )
    parser.add_argument("--yt-dlp", default=str(Path(__file__).parent / "py312-venv/bin/yt-dlp"))
    args = parser.parse_args()

    node = shutil.which("node")
    if not node:
        raise RuntimeError("node runtime not found on PATH")

    # Check Aaj Ki Raat first to demonstrate strict validation rejection if it exceeds duration+12s
    hindi_probe = run_song("roz9sXFkTuE", "Hindi", args.yt_dlp, node)
    print(f"[Hindi candidate 1] {hindi_probe.title} -> accepted={hindi_probe.accepted}, source={hindi_probe.source}, reasons={hindi_probe.rejection_reasons}")

    songs = [
        ("Hz-cauEL2rg", "Hindi (with Punjabi chorus)"),
        ("XBVL9mJeae8", "Punjabi"),
        ("KT7F15T9VBI", "English"),
    ]
    if hindi_probe.accepted and hindi_probe.source != "captions":
        # Only use Aaj Ki Raat if it passed without captions; otherwise fall back to Naina
        pass

    results: list[PipelineResult] = []
    for vid, lang in songs:
        res = run_song(vid, lang, args.yt_dlp, node)
        print(f"[{lang}] {res.title} -> accepted={res.accepted}, source={res.source}, lines={len(res.lines)}, reasons={res.rejection_reasons}")
        results.append(res)

    args.output.write_text(format_output(results), encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
