# LyricalWallpaper (`lyrical-wallpaper`)

[![CI](https://github.com/anubhav/lyricwall/actions/workflows/ci.yml/badge.svg)](https://github.com/anubhav/lyricwall/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Platform: KDE Plasma 6](https://img.shields.io/badge/Platform-KDE%20Plasma%206-orange.svg)](https://kde.org/plasma-desktop)

**LyricalWallpaper** is a modular, high-performance live synchronized-lyrics wallpaper and desktop companion ecosystem for **KDE Plasma 6** (Wayland & X11), licensed under GPL-3.0-or-later.

![LyricalWallpaper Banner](examples/banner.png)

---

## 🌟 Overview & Key Features

LyricalWallpaper transforms your desktop into an immersive, living audio-visual canvas featuring a cohesive **Triptych Editorial Layout**:

1. **Left Kinetic Music Strip**: Big editorial song/artist typography and a rotating acoustic vinyl disc with ambient pulsing glow.
2. **Center 100% Border-Free Photo Stage**: Sleek focal imagery with frosted pillarbox ambient color sampling.
3. **Right Synced Lyrics Column**: Smooth cubic-bezier scrolling synchronized live to your audio playback (supporting both Synced LRCLIB/captions and Indic Romanized script conversion).
4. **Two-Panel Sliding Shoji Privacy Gate**: Instant architectural privacy transition hiding all lyrics and metadata on demand.

---

## 🐧 Distro & Desktop Environment Support

| Distribution | Package Manager | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Arch Linux / Manjaro** | `pacman` | Fully Supported | Native packages (`mpv`, `python`, `qt6-websockets`, `ksysguard`) |
| **Fedora / RHEL** | `dnf` | Fully Supported | DNF package manager auto-detection |
| **Ubuntu / Debian / Mint** | `apt` | Fully Supported | Apt-get package manager auto-detection |
| **openSUSE Tumbleweed** | `zypper` | Fully Supported | Zypper package manager auto-detection |

- **KDE Plasma 6 (Wayland / X11)**: Full native wallpaper plugin, applet controls, and glass dock support.
- **GNOME / XFCE / wlroots**: Full companion app (`lyrical-wallpaper-gui`), daemon (`lyrical-wallpaperd`), and CLI (`lyrical-wallpaper-ctl`) support.

---

## 🚀 Quick Start & Installation

### One-Line Install
```sh
curl -fsSL https://raw.githubusercontent.com/anubhav/lyricwall/install.sh | bash
```

*(Note: Ensure `~/.local/bin` is in your shell `PATH`: `export PATH="$HOME/.local/bin:$PATH"`)*

### Local Installation & Options
```sh
./install.sh --dry-run
./install.sh --components daemon,wallpaper,controls,dock
```

### Uninstallation
```sh
./uninstall.sh
```

---

## 🎛️ Zero-Code GUI Setup & Usage

1. **Desktop Companion App**: Run `lyrical-wallpaper-gui` to manage playback, queue YouTube/local music URLs, toggle privacy mode, switch script modes (Romanized / Native), and select custom wallpaper or privacy gate images.
2. **KDE Plasma 6 Desktop Settings**: Right-click your desktop -> *Configure Desktop and Wallpaper* -> select **LyricalWallpaper** to customize background images, text colors, and display preferences.
3. **Zero-Missing-File Guarantee**: LyricalWallpaper bundles ambient dark gradient fallback assets (`default_wallpaper.jpg`, `default_privacy_gate.jpg`), ensuring an exquisite out-of-the-box experience on first load even before custom photos are selected.

---

## 🛠️ CLI & Troubleshooting

- **Check System Health**:
  ```sh
  lyrical-wallpaper-ctl doctor
  ```
- **Control Daemon**:
  ```sh
  lyrical-wallpaper-ctl toggle
  lyrical-wallpaper-ctl next
  lyrical-wallpaper-ctl privacy on
  ```

---

## 📄 License

GPL-3.0-or-later — See [LICENSE](LICENSE) for details.


