# LyricWall local feasibility record

This repository was created locally before any GitHub remote was configured.
The wallpaper source is intentionally external and is not copied here:
`/home/anubhav/Pictures/Camera/white border.png`.

## Scope

Confirm that the supplied public YouTube playlist can yield time-aligned lyric
text and that Hindi original script can be displayed in Latin letters through
romanization. No Plasma component, media player, credentials, cookies, or
personal image is included in this feasibility record.

## Result

**The time-aligned lyric retrieval part is feasible.** The supplied playlist
can be read locally, and LRCLIB supplied synchronized lines for representative
English, Hindi, and Punjabi playlist items. The line timestamps remain usable
regardless of a later text-only romanization pass.

This is not a promise that every video has correct synchronized lyrics. The
future resolver must score title/artist/duration candidates, validate
timestamps and duration, cache results, and fall back visibly to plain lyrics
or track metadata when confidence is insufficient.

## Evidence (2026-03-12)

| Representative playlist item | Source tested | Confirmed result |
| --- | --- | --- |
| Daft Punk — Harder, Better, Faster, Stronger (223 s) | LRCLIB exact lookup | synchronized record, duration 225 s |
| Aaj Ki Raat (183 s YouTube video) | LRCLIB search | synchronized Devanagari record, duration 179 s |
| White Brown Black (171 s YouTube video) | LRCLIB search | synchronized Latin-script Punjabi record, duration 176 s |
| White Brown Black | YouTube automatic `pa` captions | downloadable timed VTT, already Latin-script Punjabi |

For example, LRCLIB returned this timestamped Hindi original-script line:

```text
[00:25.76] आज की रात मज़ा हुस्न का आँखों से लीजिए
```

## Constraints discovered

- `yt-dlp --flat-playlist -J` read the public playlist `Vibe`; YouTube reported
  two unavailable videos hidden.
- `yt-dlp` needs an explicitly selected JavaScript runtime for modern YouTube
  extraction. Node is installed locally; Deno is absent.
- YouTube captions are not sufficient as the primary source: the selected
  Hindi video offered English/manual or auto-generated variants, not a
  dependable original Hindi lyric track.
- The sampled Punjabi lyrics were already Latin-script, so they need no
  romanization.
- A Devanagari-to-Latin library is available from PyPI (`aksharamukha` and
  `indic-transliteration` were discoverable), but no dependency has been added
  to this repository and a user-friendly Hindi/Punjabi output quality test is
  still required. Raw scholarly ISO/IAST output will not be used unchanged.

## Design decision forced by the probe

Use **LRCLIB first** for synchronized lyrics, with YouTube captions only as a
lower-confidence fallback. Apply romanization only to detected non-Latin
scripts and keep already Latin-script Punjabi/Hinglish unchanged. Preserve the
original script in cache so users can switch back if romanization quality is
poor.

No remote has been configured and nothing has been pushed.
