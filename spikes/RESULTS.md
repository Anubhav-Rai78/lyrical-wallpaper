# Phase 1 Spike Results

Machine verified on **2026-12-03**:
- OS / Session: Kubuntu 26.04 (`wayland`, `XDG_CURRENT_DESKTOP=KDE`)
- Plasma / Qt: `plasmashell 6.6.7`, `kpackagetool6 2.0`, Qt `6.10.2` (`/usr/lib/qt6/bin/qmllint`)
- GPU: Intel Corporation Raptor Lake-P `[UHD Graphics]` (rev 04)
- Tools verified: `mpv v0.41.0` (installed), `qml6-module-qtwebsockets` (installed), `intel-gpu-tools` (installed), `yt-dlp`, `node v18.20.8`, `pidstat` (`deno` absent; `node` works or `deno` can be installed under `$HOME/.local/share/lyricwall/deno`).

---

## S1 — Click handling on wallpaper (Folder View vs Desktop)
- **Verification method:** Inspected installed Plasma 6.6 containment QML at `/usr/share/plasma/plasmoids/org.kde.desktopcontainment/contents/ui/FolderView.qml` (lines 241–275) and `main.qml` (lines 290–317).
- **Finding:** The active desktop containment (`org.kde.plasma.folder`) places `FolderView`'s `MouseArea` above the wallpaper layer (`WallpaperItem`) with `acceptedButtons: Qt.LeftButton` (and `Qt.RightButton` over items) to drive rubber-band selection and icon interaction, and does not propagate left clicks down to the wallpaper. `AppletsLayout` also attaches press-and-hold handling in Desktop layout (`AfterPressAndHold`).
- **Result:** **Wallpapers cannot reliably receive left-clicks under Folder View (or press-and-hold under Desktop).**
- **Design change:** All interactive controls (play/pause/next/prev, seek bar, offset ±, click-a-lyric-to-seek) MUST live in the separate transparent controls plasmoid (`Plasma/Applet` in Phase 7).

## S2 — WebSocket in QML (`QtWebSockets`)
- **Package verified:** `qml6-module-qtwebsockets` (`6.10.2-1`), installing `/usr/lib/x86_64-linux-gnu/qt6/qml/QtWebSockets/libqmlwebsocketsplugin.so`.
- **QML import:** `import QtWebSockets` (`WebSocket { url: "ws://127.0.0.1:18765"; active: true }`).
- **Verification:** `spikes/s2_ws/ws_server.py` (`python3-websockets 15.0.1`) streamed 1 Hz JSON ticks; `qmllint` passed with zero warnings on `spikes/s2_ws/contents/ui/main.qml`, and `PyQt6` `QQuickView` (`QT_QPA_PLATFORM=offscreen`) loading `spikes/s2_ws/standalone_ws.qml` received `rxCount=4` in 3.5 s (`{"seq": 4, ...}`).
- **Result:** **PASS.**

## S3 — Idle / Animation Cost Baseline (`plasmashell` PID 2314)
- **Note on `intel_gpu_top`:** Kernel `perf_event_paranoid = 4` denies PMU access to unprivileged users (`Failed to initialize PMU! CAP_PERFMON is required`). GPU duty cycle was measured directly from readable DRM sysfs `/sys/class/drm/card1/gt/gt0/rc6_residency_ms` (GPU sleep residency %; active duty = `100% - RC6%`) alongside `pidstat -u -r -p 2314 1 5` and `rps_act_freq_mhz`.
- **Measured results (5 s averages each, via `spikes/s3_perf`):**
  - **(a) Static (`Mode="static"`):** `0.20%` CPU, GPU RC6 sleep `89.2%` (`10.8%` active duty), `act_freq=0 MHz`.
  - **(b) 60 fps continuous animation (`Mode="anim60"`):** `8.20%` CPU (`6.60% usr + 1.60% sys`), GPU RC6 sleep drops to `44.4%` (`55.6%` active duty).
  - **(c) Paused (`Mode="paused"`):** `0.00%` CPU, GPU RC6 sleep recovers to `85.0%` (`15.0%` active duty).
  - Baseline `plasmashell` RSS (post-test): `393440 KB` (~`384 MiB`, `2.46% MEM`; `304632 KB` / ~`297 MiB` prior to test).
- **Result:** **PASS — sets strict animation budget.**
- **Design change:** Continuous 60 fps idle loops burn ~`8%` CPU and cut GPU RC6 sleep in half. Lyric transitions must settle cleanly to zero running timers/animations between lines, side strips must update only on line change or low fixed rate, and pause detection (`S4`) must stop all animations/timers completely.

## S4 — Pause Detection (`TaskManager`, Screen Off/Lock, Battery)
- **Verification method:** Inspected `/usr/share/plasma/wallpapers/luisbocanegra.smart.video.wallpaper.reborn/contents/ui/{TasksModel.qml,ScreenModel.qml,main.qml}` and validated `spikes/s4_pause/contents/ui/main.qml` with `/usr/lib/qt6/bin/qmllint`.
- **Verified APIs on this machine:**
  - `org.kde.taskmanager 0.1` (`TasksModel`, `VirtualDesktopInfo`, `ActivityInfo`, `AbstractTasksModel.{IsWindow,IsMinimized,IsMaximized,IsFullScreen,IsActive}`). Note: `root.parent?.screenGeometry` triggers a `qmllint` `[missing-property]` warning on `QQuickItem`; guard property lookup cleanly in production QML.
  - `org.kde.plasma.plasma5support` (`engine: "powermanagement"` -> `data.Battery["State"] === "Discharging"`), plus `/sys/class/power_supply/BAT0/status` (`Full` on AC).
  - Screen lock: `org.freedesktop.ScreenSaver.GetActive` over D-Bus returned `(false,)`.
  - DPMS / screen off: `kscreen-doctor --dpms show` returned `dpms mode for screen eDP-1: on`.
- **Result:** **PASS.**

## S5 — Lyrics Hit Rate on User Playlist (`Vibe`, `PLgWxAsE9dylzJXzEJxwwAOjsJxAnuwUxx`)
- **Sample (first 20 songs in `spikes/results.json`, LRCLIB synced):**
  - Naive metadata (`probe_playlist.py`): English/Other `5/9` (`55.6%`), Hindi `1/8` (`12.5%`), Punjabi `0/3` (`0.0%`).
  - Cleaned metadata (`probe_round2b.py` + `results.json`): English/Other `5/9` (`55.6%`), Hindi `3/8` (`37.5%`), Punjabi `3/3` (`100.0%`).
- **Full 88-slot playlist + end-to-end romanization check (`spikes/pipeline_e2e.py`):**
  - `Naina` (`Hz-cauEL2rg`, Hindi + Punjabi chorus, no usable YouTube captions): accepted via `LRCLIB search` (64 synced lines).
  - `Shoot Da Order` (`XBVL9mJeae8`, Punjabi, no usable Punjabi captions): accepted via `LRCLIB search` (42 synced lines, Gurmukhi → Latin).
  - `Heat Waves` (`KT7F15T9VBI`, English, zero YouTube captions): accepted via `LRCLIB get` (64 synced lines).
- **Result:** **PASS.**
- **Design change:** Aggressive YouTube title cleaning (`|`, `feat.`, brackets, promotional tags) and multi-query LRCLIB search + `syncedlyrics` fallback + strict duration/timestamp validation are required for Hindi/Punjabi tracks.

## S6 — `kpackagetool6` Install / Remove
- **Commands verified:**
  - `kpackagetool6 -t Plasma/Wallpaper -i spikes/s6_pkg/wallpaper` → installed cleanly to `~/.local/share/plasma/wallpapers/com.lyricwall.spike.wallpaper/`
  - `kpackagetool6 -t Plasma/Applet -i spikes/s6_pkg/applet` → installed cleanly to `~/.local/share/plasma/plasmoids/com.lyricwall.spike.controls/`
  - `kpackagetool6 -t Plasma/Wallpaper -r ...` and `-t Plasma/Applet -r ...` → removed cleanly, leaving zero files behind.
- **Result:** **PASS.**

## S7 — Wallpaper Swap via D-Bus
- **Verification:**
  - `gdbus call --session --dest org.kde.plasmashell --object-path /PlasmaShell --method org.kde.PlasmaShell.evaluateScript ...` swapped screen 0 from `luisbocanegra.smart.video.wallpaper.reborn` to `com.lyricwall.spike.s3perf` and back; `org.kde.PlasmaShell.wallpaper 0` confirmed both the plugin switch and restoration of `VideoUrls`.
  - Native `org.kde.PlasmaShell.setWallpaper` also updated plugin config parameters live without restarting `plasmashell`.
- **Result:** **PASS** (both `evaluateScript` and `setWallpaper` work cleanly on Plasma `6.6.7`).

## S8 — `yt-dlp` and JS Runtime
- **Verification:** `yt-dlp --flat-playlist -J` and per-video `-J` / `--list-subs` work reliably on the user's public playlist using `--js-runtimes node:/home/anubhav/.nvm/versions/node/v18.20.8/bin/node`. `deno` is not installed globally; `install.sh` can install Deno into `~/.local/share/lyricwall/deno` (or use installed `node` / `deno` cleanly). Cookies are not required for public/unlisted playlists.
- **Result:** **PASS.**

---

## Summary of Design Changes Forced by Phase 1
1. **Controls & click-to-seek live in the transparent plasmoid (`Plasma/Applet`)**, not inside the wallpaper (`FolderView` intercepts left clicks).
2. **Event-driven animation + strict pause detection (`S3` + `S4`)**: settle animations between lines (`0%` idle CPU), update side strips only on line change or low fixed rate, and pause all timers when covered/locked/screen-off/battery.
3. **Use `org.kde.PlasmaShell.setWallpaper` / `evaluateScript` over D-Bus (`S7`)** for instant privacy swap without touching `plasmashell`.
4. **Robust YouTube title cleaning + `aksharamukha` (`RemoveSchwaHindi` + `RomanReadable` + casual Hinglish/Punjabi layer)** for Hindi/Punjabi romanization-only output (no translation).
5. **Fix `.gitignore` rule (`*.json`)** before Phase 2 so tracked `metadata.json` and example sidecars are not accidentally ignored.
