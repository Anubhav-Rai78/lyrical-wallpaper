#!/usr/bin/env python3
"""Timeboxed metadata/provider/caption retry for failures from probe_playlist.py."""
from __future__ import annotations
import argparse, json, re, subprocess, tempfile, time, urllib.parse, urllib.request
from pathlib import Path
from typing import Any
import importlib.util

BASE = Path(__file__).parent
OLD = BASE / "results.json"
OUT = BASE / "round2b-results.json"
UA = {"User-Agent": "LyricWall local quality probe (personal local use)"}
NOISE = re.compile(r"\b(official|video|lyrical|lyrics?|full song|audio|4k|hd|new|song|punjabi|hindi|haryanvi|songs?)\b", re.I)
FEAT = re.compile(r"\b(feat\.?|ft\.?)\s+.*", re.I)
BRACKETS = re.compile(r"[\[(][^\])]*[\])]", re.I)


def clean(title: str) -> str:
    title = BRACKETS.sub(" ", title or "")
    title = FEAT.sub(" ", title)
    title = re.sub(r"\s*[|]\s*.*", " ", title)
    title = re.sub(r"\b(official|full|lyrical)\s+(music\s+)?video\b", " ", title, flags=re.I)
    title = NOISE.sub(" ", title)
    return " ".join(re.sub(r"[^\w\s:'-]", " ", title).split()).strip(" -:")


def request(url: str, timeout: int = 6) -> Any:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as response:
            return {"ok": True, "data": json.load(response)}
    except Exception as exc: return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def lrc(path: str, params: dict[str, str]) -> Any:
    return request("https://lrclib.net/api/" + path + "?" + urllib.parse.urlencode(params))


def parse_lrc(text: str) -> dict[str, Any]:
    rows=[]
    for line in (text or "").splitlines():
        m=re.match(r"\[(\d+):(\d{2}(?:\.\d+)?)\]\s*(.*)",line)
        if m: rows.append((int(m.group(1))*60+float(m.group(2)),m.group(3).strip()))
    nonempty=[x for _,x in rows if x]
    return {"lines":len(nonempty),"monotonic":all(b[0]>=a[0] for a,b in zip(rows,rows[1:])),"last":rows[-1][0] if rows else None}


def video_metadata(video_id: str, ytdlp: str, node: str) -> dict[str, Any]:
    cmd=[ytdlp,"--ignore-config","--no-cache-dir","--no-warnings","--js-runtimes",f"node:{node}","-J",f"https://www.youtube.com/watch?v={video_id}"]
    try:
        data=json.loads(subprocess.check_output(cmd,text=True,timeout=60))
        return {k:data.get(k) for k in ("id","title","duration","artist","track","album","uploader","channel","categories")}
    except Exception as exc: return {"id":video_id,"metadata_error":f"{type(exc).__name__}: {exc}"}


def caption(video_id: str, ytdlp: str, node: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as directory:
        template=str(Path(directory)/"cap.%(ext)s")
        cmd=[ytdlp,"--ignore-config","--no-cache-dir","--no-warnings","--js-runtimes",f"node:{node}","--write-auto-subs","--write-subs","--sub-langs","all","--sub-format","vtt","--skip-download","-o",template,f"https://www.youtube.com/watch?v={video_id}"]
        try: subprocess.run(cmd,text=True,capture_output=True,timeout=70,check=False)
        except Exception as exc: return {"usable":False,"error":str(exc)}
        files=list(Path(directory).glob("*.vtt"))
        best=None
        for file in files:
            cues=[]; start=None
            for line in file.read_text(errors="replace").splitlines():
                m=re.match(r"(\d\d):(\d\d):(\d\d\.\d+)\s+-->",line)
                if m: start=int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3)); continue
                if start is not None and line and not line.startswith("WEBVTT") and not line.startswith("Kind:") and not line.startswith("Language:"):
                    text=re.sub(r"<[^>]+>","",line).strip(); cues.append((start,text)); start=None
            unique=[]
            for cue in cues:
                if not unique or cue[1] != unique[-1][1]: unique.append(cue)
            valid=len(unique)>=4 and all(b[0]>=a[0] for a,b in zip(unique,unique[1:]))
            row={"language":file.name.split(".")[-2],"cues":len(cues),"unique_lines":len(unique),"monotonic":all(b[0]>=a[0] for a,b in zip(unique,unique[1:])),"usable":valid}
            if best is None or row["unique_lines"]>best["unique_lines"]: best=row
        return best or {"usable":False,"reason":"no downloaded VTT"}


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--input",type=Path,default=OLD); parser.add_argument("--output",type=Path,default=OUT); parser.add_argument("--limit",type=int,default=51); parser.add_argument("--yt-dlp",default="yt-dlp")
    args=parser.parse_args(); node=subprocess.check_output(["sh","-c","command -v node"],text=True).strip()
    old=json.loads(args.input.read_text()); failed=[r for r in old["records"] if not r.get("accepted")][:args.limit]
    syncedlyrics_available=importlib.util.find_spec("syncedlyrics") is not None
    records=[]
    for position, row in enumerate(failed,1):
        video=row.get("video") or {}; video_id=video.get("id")
        if not video_id:
            records.append({"index":row["index"],"old_title":None,"state":"nothing","reason":"unavailable"}); continue
        meta=video_metadata(video_id,args.yt_dlp,node)
        raw=meta.get("title") or video.get("title") or ""
        track=meta.get("track") or clean(raw); artist=meta.get("artist") or meta.get("uploader") or ""
        queries=[]
        for value in (track,f"{artist} {track}".strip(),clean(raw)):
            if value and value not in queries: queries.append(value)
        attempts=[]; candidates=[]
        if artist and track:
            got=lrc("get",{"artist_name":artist,"track_name":track,"duration":str(meta.get("duration") or "")}); attempts.append({"kind":"get","query":f"{artist} — {track}","result":got})
            if got.get("ok"): candidates.append(("LRCLIB get",got["data"]))
            time.sleep(1)
        for query in queries[:3]:
            found=lrc("search",{"q":query}); attempts.append({"kind":"search","query":query,"result":found})
            if found.get("ok"): candidates += [("LRCLIB search",item) for item in found["data"][:12]]
            time.sleep(1)
        chosen=None
        for source, item in candidates:
            parsed=parse_lrc(item.get("syncedLyrics") or "")
            duration=item.get("duration"); vd=meta.get("duration")
            delta=abs(float(duration)-float(vd)) if duration and vd else None
            if item.get("syncedLyrics") and parsed["lines"]>=4 and parsed["monotonic"] and (delta is None or delta<=max(12,float(vd)*.08)):
                chosen={"source":source,"id":item.get("id"),"artist":item.get("artistName"),"track":item.get("trackName"),"state":"synced","parsed":parsed,"lyrics":item.get("syncedLyrics")}; break
            if chosen is None and item.get("plainLyrics") and (delta is None or delta<=max(12,float(vd)*.08)):
                chosen={"source":source,"id":item.get("id"),"artist":item.get("artistName"),"track":item.get("trackName"),"state":"plain","lyrics":item.get("plainLyrics")}
        provider={"syncedlyrics_installed":syncedlyrics_available,"attempted":False}
        if syncedlyrics_available and not chosen:
            try:
                import syncedlyrics
                provider["attempted"]=True; provider["result"]=syncedlyrics.search(queries[0],enhance=True)
            except Exception as exc: provider["error"]=f"{type(exc).__name__}: {exc}"
        cap=caption(video_id,args.yt_dlp,node)
        state=chosen["state"] if chosen else ("captions_only" if cap.get("usable") else "nothing")
        records.append({"index":row["index"],"old_title":raw,"cleaned_title":track,"artist":artist,"metadata":meta,"queries":queries,"lrclib_attempts":attempts,"match":chosen,"syncedlyrics":provider,"captions":cap,"state":state})
        args.output.write_text(json.dumps({"generated_at":time.time(),"records":records},ensure_ascii=False,indent=2))
        print(f"{position}/{len(failed)} {row['index']:02d}: {state} | {track}",flush=True)
    payload={"generated_at":time.time(),"records":records}; args.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    from collections import Counter
    print("ROUND2B",Counter(r["state"] for r in records)); return 0

if __name__=="__main__": raise SystemExit(main())
