# LyricalWallpaper Architecture & Data Flow

## System Architecture Diagram

```
 +-------------------------------------------------------------------------+
 |                         KDE Plasma 6 Desktop                            |
 |                                                                         |
 |  +-------------------------+  +--------------------------------------+  |
 |  | com.lyricwall.wallpaper |  |  com.lyricwall.controls / .dock      |  |
 |  | (Live Wallpaper Plugin) |  |  (Applet Widgets in Panel/Sidebar)   |  |
 |  +-------------------------+  +--------------------------------------+  |
 |               |                            |                            |
 |               +-------------+  +-----------+                            |
 |                             |  |                                        |
 +-----------------------------|--|----------------------------------------+
                               |  |
                               v  v (WebSocket + REST HTTP API @ 127.0.0.1)
 +-------------------------------------------------------------------------+
 |                          lyrical-wallpaperd                             |
 |                                                                         |
 |  +------------------+  +------------------+  +-----------------------+  |
 |  |   MPVPlayer /    |  |  LRCLIB / Sync   |  |   Secure Auth Token   |  |
 |  |   MPRIS2 Source  |  |  Lyrics Resolver |  |   (0o600 permissions) |  |
 |  +------------------+  +------------------+  +-----------------------+  |
 +-------------------------------------------------------------------------+
                               ^
                               | (GUI Control & Queue Management)
 +-------------------------------------------------------------------------+
 |                        lyrical-wallpaper-gui                            |
 |                        (PyQt6 + QML Companion App)                      |
 +-------------------------------------------------------------------------+
```

## Data Flow & State Synchronization

1. **Audio Playback**: `lyrical-wallpaperd` monitors media players via MPV IPC or MPRIS2.
2. **Metadata & Lyrics Resolution**: The daemon resolves track metadata (title, artist, duration) using `yt-dlp` and fetches time-synced lyrics from LRCLIB or YouTube captions, applying Indic Romanization if requested.
3. **WebSocket Broadcast**: Real-time playback position, active lyric lines, track metadata, and privacy mode state are pushed over local authenticated WebSockets (`ws://127.0.0.1:8765/?token=...`) to the KDE wallpaper plugin and desktop app.
4. **Instant Image Updates**: Custom wallpaper and privacy gate images selected in the GUI or KDE settings are verified with Pillow, saved atomically to `~/.cache/lyrical-wallpaper/`, and broadcast with an `image_rev` increment query param (`?v=...`) for instant GPU texture reloading.
