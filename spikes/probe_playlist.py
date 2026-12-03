#!/usr/bin/env python3
"""Local full-playlist LRCLIB quality probe; raw output is git-ignored."""
from __future__ import annotations
import argparse
import difflib
import json
import re
import subprocess
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API = "https://lrclib.net/api/"
HEADERS = {"User-Agent": "LyricWall local quality probe (personal local use)"}
VARIANTS = re.compile(r"\b(remix|live|cover|slowed|sped[ -]?up|8d|nightcore|reverb|lofi|lo-fi|karaoke|instrumental)\b", re.I)
NOISE = re.compile(r"\b(official (music |lyric |video )?|full (video |song )?|lyrical|audio|4k|hd|video song)\b", re.I)
BRACKETS = re.compile(r"[\[(][^\])]*[\])]", re.I)


def api(path: str, params: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(API + path + "?" + urllib.parse.urlencode(params), headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            return {"ok": True, "status": response.status, "data": json.load(response)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    finally:
        time.sleep(1)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = NOISE.sub(" ", BRACKETS.sub(" ", text))
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def score(left: str, right: str) -> float:
    return difflib.SequenceMatcher(None, norm(left), norm(right)).ratio() * 100


def candidate_score(query: str, candidate: dict[str, Any]) -> float:
    """Allow uploader/artist prefixes but score title alone when it is cleaner."""
    track = candidate.get("trackName") or ""
    combined = f"{candidate.get('artistName') or ''} {track}".strip()
    return max(score(query, track), score(query, combined))


def variants(text: str) -> set[str]:
    return {m.group(1).casefold() for m in VARIANTS.finditer(text or "")}


def parse_synced(text: str) -> tuple[int, bool, float | None, list[str]]:
    result: list[tuple[float, str]] = []
    for raw in (text or "").splitlines():
        match = re.match(r"^\[(\d+):(\d{2}(?:\.\d+)?)\]\s*(.*)$", raw)
        if match:
            result.append((int(match.group(1)) * 60 + float(match.group(2)), match.group(3).strip()))
    lines = [line for _, line in result if line]
    return len(lines), all(b[0] >= a[0] for a, b in zip(result, result[1:])), result[-1][0] if result else None, lines


def language(lines: list[str], title: str) -> str:
    text = " ".join(lines)
    if any("\u0900" <= c <= "\u097f" for c in text): return "Hindi/Devanagari"
    if any("\u0a00" <= c <= "\u0a7f" for c in text): return "Punjabi/Gurmukhi"
    if any("\u0600" <= c <= "\u06ff" for c in text): return "Arabic-script/unknown"
    if re.search(r"\b(punjabi|jatt|au jla|diljit|jass|sidhu|ammy|gippy)\b", title, re.I): return "Punjabi/Latin (inferred)"
    return "Latin/unknown"


def metadata(entry: dict[str, Any]) -> tuple[str, str]:
    title, uploader = entry.get("title") or "", entry.get("uploader") or ""
    if " - " in title:
        first, rest = title.split(" - ", 1)
        if len(first) < 60: return first.strip(), rest.strip()
    return uploader, title


def assess(candidate: dict[str, Any], video: dict[str, Any], query_title: str) -> tuple[bool, list[str], dict[str, Any]]:
    synced, plain = candidate.get("syncedLyrics") or "", candidate.get("plainLyrics") or ""
    count, monotonic, last, lines = parse_synced(synced)
    duration, video_duration = candidate.get("duration"), video.get("duration")
    delta = abs(float(duration) - float(video_duration)) if duration and video_duration else None
    title_score = candidate_score(query_title, candidate)
    source_variants = variants((video.get("title") or "") + " " + query_title)
    target_variants = variants((candidate.get("trackName") or "") + " " + (candidate.get("artistName") or ""))
    reasons: list[str] = []
    if title_score < 70: reasons.append(f"title score {title_score:.0f}<70")
    if delta is not None and delta > max(12, float(video_duration) * .08): reasons.append(f"duration delta {delta:.1f}s exceeds max(12s,8%)")
    if source_variants != target_variants: reasons.append("variant mismatch: " + "/".join(sorted(source_variants or target_variants)))
    if synced and count < 4: reasons.append(f"only {count} nonempty timed lines")
    if synced and not monotonic: reasons.append("non-monotonic timestamps")
    if synced and last is not None and video_duration and last > float(video_duration) + 12: reasons.append("last timestamp exceeds video duration +12s")
    if not synced and not plain: reasons.append("candidate has no lyrics")
    return not reasons, reasons, {"title_score": round(title_score, 1), "duration_delta": delta, "line_count": count, "monotonic": monotonic, "last_timestamp": last, "language": language(lines if synced else plain.splitlines(), video.get("title") or "")}


def captions(video_id: str, yt_dlp: str, node: str) -> tuple[bool, str]:
    command = [yt_dlp, "--ignore-config", "--no-cache-dir", "--no-warnings", "--js-runtimes", f"node:{node}", "--list-subs", f"https://www.youtube.com/watch?v={video_id}"]
    try:
        run = subprocess.run(command, text=True, capture_output=True, timeout=50, check=False)
        output = run.stdout + run.stderr
        return ("Available subtitles" in output or "Available automatic captions" in output), output[-4000:]
    except Exception as exc:
        return False, f"caption probe error: {type(exc).__name__}: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("playlist_url")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--yt-dlp", default="yt-dlp")
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    node = subprocess.check_output(["sh", "-c", f"command -v {args.node}"], text=True).strip()
    command = [args.yt_dlp, "--ignore-config", "--no-cache-dir", "--no-warnings", "--js-runtimes", f"node:{node}", "--flat-playlist", "-J", args.playlist_url]
    playlist = json.loads(subprocess.check_output(command, text=True))
    records: list[dict[str, Any]] = []
    for index, entry in enumerate(playlist.get("entries") or [], 1):
        if not entry or not entry.get("id") or not entry.get("title"):
            records.append({"index": index, "video": entry, "source": "none", "state": "none", "accepted": False, "reason": ["unavailable or incomplete playlist entry"]})
            continue
        artist, track = metadata(entry)
        # Search the raw video title as well as the extracted artist/title.
        # Long YouTube titles frequently defeat heuristic metadata splitting.
        get = api("get", {"artist_name": artist, "track_name": track, "duration": entry.get("duration") or ""})
        search = api("search", {"q": entry.get("title") or f"{artist} {track}".strip()})
        candidates: list[tuple[str, dict[str, Any]]] = []
        if get.get("ok"): candidates.append(("LRCLIB get", get["data"]))
        if search.get("ok"): candidates += [("LRCLIB search", item) for item in search["data"][:20]]
        assessed = []
        for source, candidate in candidates:
            accepted, reasons, metrics = assess(candidate, entry, entry.get("title") or track)
            assessed.append({"source": source, "candidate": candidate, "accepted": accepted, "reasons": reasons, "metrics": metrics})
        valid = [row for row in assessed if row["accepted"]]
        valid.sort(key=lambda row: (row["source"] != "LRCLIB get", -row["metrics"]["title_score"], row["metrics"]["duration_delta"] or 999))
        if valid:
            chosen = valid[0]; candidate = chosen["candidate"]
            records.append({"index": index, "video": entry, "derived_artist": artist, "derived_title": track, "source": chosen["source"], "state": "synced" if candidate.get("syncedLyrics") else "plain", "accepted": True, "reason": [], "matched": {key: candidate.get(key) for key in ("id", "artistName", "trackName", "duration")}, "metrics": chosen["metrics"], "get": get, "search": search, "assessed": assessed})
            continue
        available, detail = captions(entry["id"], args.yt_dlp, node)
        reasons = sorted({reason for row in assessed for reason in row["reasons"]}) or ["no LRCLIB candidates"]
        records.append({"index": index, "video": entry, "derived_artist": artist, "derived_title": track, "source": "captions" if available else "none", "state": "plain" if available else "none", "accepted": False, "reason": reasons, "caption_probe": detail, "get": get, "search": search, "assessed": assessed})
    payload = {"playlist": {key: playlist.get(key) for key in ("id", "title", "webpage_url")}, "generated_at": time.time(), "thresholds": {"title_score_min": 70, "duration_tolerance": "max(12 seconds, 8% of video duration)", "min_synced_lines": 4, "last_timestamp_slack_seconds": 12}, "records": records}
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    buckets: dict[str, dict[str, int]] = {}
    for row in records:
        lang = row.get("metrics", {}).get("language", "Unknown")
        bucket = buckets.setdefault(lang, {"total": 0, "synced": 0, "plain": 0, "none": 0}); bucket["total"] += 1; bucket[row["state"]] += 1
    print("SUMMARY:")
    for lang, bucket in sorted(buckets.items()):
        n = bucket["total"] or 1; print(f"{lang}: n={n} synced={bucket['synced']/n:.1%} plain={bucket['plain']/n:.1%} none={bucket['none']/n:.1%}")
    all_counts = {state: sum(row["state"] == state for row in records) for state in ("synced", "plain", "none")}; n = len(records) or 1
    print(f"ALL: n={len(records)} synced={all_counts['synced']/n:.1%} plain={all_counts['plain']/n:.1%} none={all_counts['none']/n:.1%}")
    print("FAILURES_AND_REJECTED_MATCHES:")
    for row in records:
        if row["accepted"]: continue
        video = row.get("video") or {}; assessed = row.get("assessed") or []
        best = max(assessed, key=lambda item: item["metrics"]["title_score"], default=None)
        matched = "-" if not best else f"{best['candidate'].get('artistName','?')} — {best['candidate'].get('trackName','?')} ({best['source']})"
        print(f"{row['index']:02d} | {video.get('title','<unavailable>')} | language={row.get('metrics',{}).get('language','Unknown')} | matched={matched} | source={row['source']} | state={row['state']} | accepted=no | reason={'; '.join(row['reason'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
