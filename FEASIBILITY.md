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

## Full-playlist second probe (2026-03-12)

`spikes/probe_playlist.py` ran against the whole supplied playlist using
`yt-dlp --flat-playlist -J` and the local Node runtime. It inspected 88 playlist
slots (including unavailable entries). Raw responses and any provider lyric text
are intentionally confined to ignored `spikes/results.json` (about 17 MB) and
are not committed.

| Group classified from validated lyric script | Entries | Synced | Caption fallback available | No accepted lyric match |
| --- | ---: | ---: | ---: | ---: |
| Latin / language unknown | 37 | 91.9% | 8.1% | 0.0% |
| Unknown (no accepted LRCLIB lyric script to inspect) | 51 | 0.0% | 58.8% | 41.2% |
| **All playlist slots** | **88** | **38.6%** | **37.5%** | **23.9%** |

This is deliberately **not** an English/Hindi/Punjabi rate. Language inferred
from video titles would be unreliable; only validated lyric script is classified.
The weak result for Indian tracks is largely metadata extraction: long YouTube
video titles do not yield dependable artist/title fields, even though the manual
first probe found LRCLIB records for *Aaj Ki Raat* and *White Brown Black*.

The probe rejected, rather than silently accepting, several concrete bad or
insufficient candidates: a candidate for *Shattered Memories* had instrumental
and large-duration conflicts; *Songs that keep you awake* produced an unrelated
`I Kissed A Girl` candidate with a 2,410-second duration conflict; the
*Overtown Lights* candidates lacked lyrics and were about 121–122 seconds away;
and two unavailable playlist slots were retained as explicit failures. Playlist,
ambience, extended-loop, and soundtrack videos are also correctly visible as
non-song / no-match cases instead of contaminating lyrics.

### Candidate gates recommended by measured probe

- Exact normalized title or a fuzzy score of **at least 70/100**, calculated both
  against track name and `artist + track` because uploader-prefixed titles are
  common.
- Reject a duration difference greater than **max(12 seconds, 8% of video
  duration)**. The first probe's true examples were 2–5 seconds apart, while
  obvious false candidates were 121 seconds or more apart.
- Treat `live`, `cover`, `remix`, `slowed`, `sped up`, `8D`, `nightcore`,
  `reverb`, `lofi`, `karaoke`, and `instrumental` as version markers; reject if
  source and candidate marker sets differ.
- For synchronized text require **at least four nonempty timed lines**, timestamps
  that are nondecreasing, and a final timestamp no later than video duration +
  **12 seconds**.
- Do not consider caption availability a successful lyric match. It is a lower
  confidence fallback that needs separate download/parse/validation.

### Isolated yt-dlp and romanization check

A throwaway ignored venv at `spikes/yt-dlp-venv/` installed an updated yt-dlp
(`2026.11.23`) without changing the system installation. It was tested with the
explicit `--js-runtimes node:/absolute/path` setting; Node is sufficient and Deno
remains absent.

Romanization is **not ready for product UI**. `aksharamukha` cannot currently
import under this environment's Python 3.14 (`ast.Str` was removed). The second
available approach, `indic-transliteration`, emits scholarly ITRANS/Harvard-
Kyoto-style output rather than casual lyric spellings. The existing retrieved
Hindi example demonstrates the target transformation: `आज की रात मज़ा हुस्न का
आँखों से लीजिए` should read approximately `Aaj ki raat maza husn ka aankhon se
lijiye`, not raw ISO/IAST or ITRANS. The full automated run did not yield the
requested 20 Devanagari and 10 Gurmukhi *validated* lines because its conservative
metadata matcher rejected the long Indian YouTube titles; Latin Punjabi must stay
unchanged.

## Verdict

**No — lyric quality is not yet sufficient to build the real product.** LRCLIB
sync quality is promising for clean metadata, and the validation gates should be
kept, but product work requires (1) a robust music-metadata resolver for noisy
YouTube titles, (2) downloading/parsing and validating captions rather than
counting availability, and (3) a tested casual Hindi/Punjabi romanization engine
plus a song-style rule layer evaluated on real script samples. Preserve original
script in the cache and only romanize non-Latin lines after that validation.

No remote has been configured and nothing has been pushed.
