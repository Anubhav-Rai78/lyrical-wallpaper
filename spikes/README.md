# Local quality probes

`probe_playlist.py` performs the second feasibility probe requested for the
configured playlist. It saves raw LRCLIB/YouTube metadata and potentially
copyrighted lyric provider responses in `results.json`; that file is ignored
and must not be committed.

Run with:

```sh
python3 spikes/probe_playlist.py 'PLAYLIST_URL' | tee spikes/probe-summary.txt
```

The script uses the installed `node` executable explicitly through yt-dlp's
`--js-runtimes node:/absolute/path` option. It limits LRCLIB calls to four
seconds and pauses one second after each request.
