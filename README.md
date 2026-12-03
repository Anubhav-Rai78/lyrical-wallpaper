# LyricWall

A modular, open-source live-lyrics wallpaper and companion controls widget for **KDE Plasma 6** (Wayland), written under GPL-3.0.

> **Status:** Early phase-by-phase build (currently Phase 2: repository skeleton, stub Plasma packages, and manifest-tracked installer/uninstaller).

## Layout

- `daemon/` — `lyricwalld` background Python daemon (YouTube playlist/metadata resolution, lyric providers, cache, `mpv` IPC playback, local WebSocket state server, romanization)
- `cli/` — `lyricwallctl` command-line controller and standalone manifest uninstaller
- `plasma/wallpaper/` — `Plasma/Wallpaper` QML plugin (`com.lyricwall.wallpaper`)
- `plasma/controls/` — `Plasma/Applet` transparent controls plasmoid (`com.lyricwall.controls`)
- `tools/mask-editor/` — obstacle/zone sidecar mask editor (Phase 10)
- `packaging/` — systemd user unit (`lyricwalld.service`)
- `spikes/` — Phase 1 feasibility probes and verification results (`spikes/RESULTS.md`)

## Quick Install / Uninstall

```sh
./install.sh --dry-run
./install.sh
./uninstall.sh
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.
