#!/usr/bin/env bash
set -euo pipefail

install_bin_file() {
    local src="$1"
    local dst="$2"
    rm -f "$dst"
    install -m 755 "$src" "$dst"
}


REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

COMPONENTS="daemon,wallpaper,controls"
DRY_RUN=0
ASSUME_YES=0
SKIP_DENO=0

usage() {
    cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Options:
  --components LIST   Comma-separated components: daemon,wallpaper,controls,indic
                      (default: daemon,wallpaper,controls)
  --dry-run           Print planned actions without modifying the filesystem
  --yes               Skip confirmation prompts (never auto-runs sudo)
  --skip-deno         Skip downloading/installing Deno into ~/.local/share/lyricwall/deno
  -h, --help          Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --components)
            COMPONENTS="${2:-}"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --yes|-y)
            ASSUME_YES=1
            shift
            ;;
        --skip-deno)
            SKIP_DENO=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"

LYRICWALL_DATA="$DATA_HOME/lyricwall"
LYRICWALL_CONFIG="$CONFIG_HOME/lyricwall"
LYRICWALL_CACHE="$CACHE_HOME/lyricwall"
BIN_DIR="$HOME/.local/bin"
SYSTEMD_USER_DIR="$CONFIG_HOME/systemd/user"
CLI_DEST="$BIN_DIR/lyricwallctl"
UNIT_DEST="$SYSTEMD_USER_DIR/lyricwalld.service"
VENV_DIR="$LYRICWALL_DATA/venv"
DENO_DIR="$LYRICWALL_DATA/deno"
PREV_WP_FILE="$LYRICWALL_DATA/previous_wallpaper.json"
MANIFEST_FILE="$LYRICWALL_DATA/manifest.json"

has_component() {
    local target="$1"
    IFS=',' read -ra parts <<<"$COMPONENTS"
    for p in "${parts[@]}"; do
        if [[ "${p// /}" == "$target" ]]; then
            return 0
        fi
    done
    return 1
}

# 1. Preflight checks
echo "=== LyricalWallpaper Preflight ==="
PLASMA_VER="$(plasmashell --version 2>/dev/null || echo 'unknown')"
SESSION_TYPE="${XDG_SESSION_TYPE:-unknown}"
echo "Plasma   : $PLASMA_VER"
echo "Session  : $SESSION_TYPE"
echo "HOME     : $HOME"
echo "Selected : $COMPONENTS"

# Detect package manager
PKG_MANAGER=""
if command -v apt-get &>/dev/null; then
    PKG_MANAGER="apt"
elif command -v dnf &>/dev/null; then
    PKG_MANAGER="dnf"
elif command -v pacman &>/dev/null; then
    PKG_MANAGER="pacman"
elif command -v zypper &>/dev/null; then
    PKG_MANAGER="zypper"
fi

echo "Package Manager: ${PKG_MANAGER:-unknown}"

MISSING_PKGS=()
if [[ "$PKG_MANAGER" == "apt" ]]; then
    REQUIRED_PKGS=("mpv" "python3-venv" "qml6-module-qtwebsockets")
    for pkg in "${REQUIRED_PKGS[@]}"; do
        if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q "install ok installed"; then
            MISSING_PKGS+=("$pkg")
        fi
    done
elif [[ "$PKG_MANAGER" == "dnf" ]]; then
    REQUIRED_PKGS=("mpv" "python3-virtualenv" "kf6-kdeclarate" "qt6-qtwebsockets")
    for pkg in "${REQUIRED_PKGS[@]}"; do
        if ! rpm -q "$pkg" &>/dev/null; then
            MISSING_PKGS+=("$pkg")
        fi
    done
elif [[ "$PKG_MANAGER" == "pacman" ]]; then
    REQUIRED_PKGS=("mpv" "python" "qt6-websockets" "ksysguard" "kpackage")
    for pkg in "${REQUIRED_PKGS[@]}"; do
        if ! pacman -Q "$pkg" &>/dev/null; then
            MISSING_PKGS+=("$pkg")
        fi
    done
elif [[ "$PKG_MANAGER" == "zypper" ]]; then
    REQUIRED_PKGS=("mpv" "python3-virtualenv" "libQt6WebSockets6" "ksysstats" "kpackage")
    for pkg in "${REQUIRED_PKGS[@]}"; do
        if ! rpm -q "$pkg" &>/dev/null; then
            MISSING_PKGS+=("$pkg")
        fi
    done
else
    # Fallback binary checks
    for bin in mpv python3 kpackagetool6; do
        if ! command -v "$bin" &>/dev/null; then
            MISSING_PKGS+=("$bin")
        fi
    done
fi

if [[ ${#MISSING_PKGS[@]} -gt 0 ]]; then
    echo "Missing system packages detected: ${MISSING_PKGS[*]}"
    if [[ "$PKG_MANAGER" == "apt" ]]; then
        echo "  sudo apt install -y ${MISSING_PKGS[*]}"
    elif [[ "$PKG_MANAGER" == "dnf" ]]; then
        echo "  sudo dnf install -y ${MISSING_PKGS[*]}"
    elif [[ "$PKG_MANAGER" == "pacman" ]]; then
        echo "  sudo pacman -S --needed ${MISSING_PKGS[*]}"
    elif [[ "$PKG_MANAGER" == "zypper" ]]; then
        echo "  sudo zypper install -y ${MISSING_PKGS[*]}"
    fi
    if [[ $DRY_RUN -eq 0 && -t 0 ]]; then
        read -r -p "Continue installation despite missing system packages? [y/N]: " cont
        if [[ "${cont,,}" != "y" && "${cont,,}" != "yes" ]]; then
            exit 1
        fi
    elif [[ $DRY_RUN -eq 0 && ! -t 0 ]]; then
        echo "[info] Non-interactive install; proceeding with best effort."
    fi
fi

# Helper to track newly created directories before creating them
CREATED_DIRS=()
ensure_dir() {
    local dir="$1"
    if [[ $DRY_RUN -eq 1 ]]; then
        if [[ ! -d "$dir" ]]; then
            echo "[dry-run] Would mkdir -p $dir"
        fi
        return 0
    fi
    # Walk ancestors under $HOME that don't exist yet
    local cur="$dir"
    local to_record=()
    while [[ "$cur" != "$HOME" && "$cur" != "/" && ! -e "$cur" ]]; do
        to_record+=("$cur")
        cur="$(dirname "$cur")"
    done
    mkdir -p "$dir"
    for (( idx=${#to_record[@]}-1; idx>=0; idx-- )); do
        CREATED_DIRS+=("${to_record[$idx]}")
    done
}

COMMANDS_RUN=()
KPACKAGES=()
PATHS_CREATED=()

record_cmd() {
    COMMANDS_RUN+=("$1")
}

# Confirmation when installing interactively
if [[ $DRY_RUN -eq 0 && $ASSUME_YES -eq 0 && -t 0 ]]; then
    read -r -p "Install LyricalWallpaper into $HOME? [Y/n]: " reply
    if [[ "${reply,,}" == "n" || "${reply,,}" == "no" ]]; then
        echo "Aborted."
        exit 0
    fi
fi

# Ensure core dirs
ensure_dir "$LYRICWALL_DATA"
ensure_dir "$LYRICWALL_CONFIG"
ensure_dir "$LYRICWALL_CACHE"
ensure_dir "$BIN_DIR"

# 2. Save current wallpaper config (best effort)
if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] Would capture current Plasma wallpaper state to $PREV_WP_FILE"
else
    /usr/bin/python3 - "$PREV_WP_FILE" "$CONFIG_HOME/plasma-org.kde.plasma.desktop-appletsrc" <<'PYEOF'
import configparser, json, os, re, subprocess, sys
from pathlib import Path

out_path = Path(sys.argv[1])
appletsrc = Path(sys.argv[2])
record = {"wallpaperPlugin": None, "parameters": {}, "source": None}

# Try live D-Bus if running under the real user HOME
if os.environ.get("DBUS_SESSION_BUS_ADDRESS") and Path.home() == Path(os.path.expanduser("~")):
    try:
        raw = subprocess.check_output(
            [
                "gdbus", "call", "--session",
                "--dest", "org.kde.plasmashell",
                "--object-path", "/PlasmaShell",
                "--method", "org.kde.PlasmaShell.wallpaper", "0",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        m = re.search(r"'wallpaperPlugin': <'([^']+)'>", raw)
        if m:
            record["wallpaperPlugin"] = m.group(1)
            record["source"] = "dbus"
    except Exception:
        pass

# Parse appletsrc for exact containment wallpaper parameters
if appletsrc.exists():
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read(appletsrc, encoding="utf-8")
        target_cont = None
        for sec in cp.sections():
            if re.fullmatch(r"Containments\]\[\d+", sec) and cp.get(sec, "wallpaperplugin", fallback=None):
                if cp.get(sec, "plugin", fallback="") in ("org.kde.plasma.folder", "org.kde.desktopcontainment"):
                    target_cont = sec
                    break
        if target_cont:
            plugin = cp.get(target_cont, "wallpaperplugin")
            record["wallpaperPlugin"] = record["wallpaperPlugin"] or plugin
            record["source"] = record["source"] or "appletsrc"
            wp_sec = f"{target_cont}][Wallpaper][{plugin}][General"
            if cp.has_section(wp_sec):
                record["parameters"] = dict(cp.items(wp_sec))
    except Exception:
        pass

out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
PYEOF
    PATHS_CREATED+=("$PREV_WP_FILE")
fi

        # 3. Daemon component (venv, pip install, Deno, systemd unit, CLI)
if has_component "daemon"; then
    export PIP_CACHE_DIR="$LYRICWALL_CACHE/pip"
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[dry-run] Would create Python venv at $VENV_DIR and install $REPO_ROOT/daemon"
        echo "[dry-run] Would install $CLI_DEST and $UNIT_DEST"
        [[ $SKIP_DENO -eq 0 ]] && echo "[dry-run] Would ensure Deno in $DENO_DIR"
    else
        ensure_dir "$SYSTEMD_USER_DIR"
        if [[ ! -d "$VENV_DIR" ]]; then
            /usr/bin/python3 -m venv "$VENV_DIR"
            record_cmd "/usr/bin/python3 -m venv $VENV_DIR"
        fi
        # Install daemon package (with indic extra if requested)
        PIP_TARGET="$REPO_ROOT/daemon[providers,gui]"
        if has_component "indic"; then
            PIP_TARGET="$REPO_ROOT/daemon[providers,indic,gui]"
        fi
        "$VENV_DIR/bin/pip" install --quiet "$PIP_TARGET" \
            || "$VENV_DIR/bin/pip" install --quiet --no-build-isolation "$PIP_TARGET"
        record_cmd "$VENV_DIR/bin/pip install $PIP_TARGET"
        PATHS_CREATED+=("$VENV_DIR")

        if [[ $SKIP_DENO -eq 0 && ! -x "$DENO_DIR/bin/deno" ]]; then
            if command -v curl >/dev/null 2>&1; then
                ensure_dir "$DENO_DIR"
                curl -fsSL https://deno.land/install.sh | DENO_INSTALL="$DENO_DIR" sh -s -- -y >/dev/null
                record_cmd "DENO_INSTALL=$DENO_DIR deno install"
                PATHS_CREATED+=("$DENO_DIR")
            else
                echo "[warn] curl not found; skipping Deno install" >&2
            fi
        fi

        install_bin_file "$REPO_ROOT/cli/lyricwallctl" "$BIN_DIR/lyricwallctl"
        install_bin_file "$REPO_ROOT/cli/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl"
        install_bin_file "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyricwall-gui"
        install -m 755 "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper-gui"
        install_bin_file "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper"
        chmod +x "$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper" "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl"
        PYTHON_PATH="/usr/bin/python3"
        if [[ -x "$VENV_DIR/bin/python3" ]]; then
            PYTHON_PATH="$VENV_DIR/bin/python3"
        fi
        for b in "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl" "$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper"; do
            sed -i "1s|#!.*|#!$PYTHON_PATH|" "$b"
        done
        PATHS_CREATED+=("$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper" "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl")

        ensure_dir "$DATA_HOME/applications"
        cp "$REPO_ROOT/packaging/lyricwall.desktop" "$DATA_HOME/applications/lyricwall.desktop"
        PATHS_CREATED+=("$DATA_HOME/applications/lyricwall.desktop")

        ensure_dir "$DATA_HOME/icons/hicolor/scalable/apps"
        cp "$REPO_ROOT/packaging/lyricwall.svg" "$DATA_HOME/icons/hicolor/scalable/apps/lyricwall.svg"

        # Copy GUI app directory
        if [[ -d "$REPO_ROOT/app" ]]; then
            rm -rf "$LYRICWALL_DATA/app"
            cp -r "$REPO_ROOT/app" "$LYRICWALL_DATA/app"
            PATHS_CREATED+=("$LYRICWALL_DATA/app")
        fi
        PATHS_CREATED+=("$DATA_HOME/icons/hicolor/scalable/apps/lyricwall.svg")

        if command -v kbuildsycoca6 >/dev/null 2>&1; then
            kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
        fi

        chmod +x "$CLI_DEST"
        PATHS_CREATED+=("$CLI_DEST")
        record_cmd "install $CLI_DEST"

        cp "$REPO_ROOT/packaging/lyricwalld.service" "$UNIT_DEST"
        PATHS_CREATED+=("$UNIT_DEST")
        record_cmd "install $UNIT_DEST"
    fi
else
    # Always install CLI so `lyricwallctl uninstall` works standalone
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[dry-run] Would install $CLI_DEST"
    else
        install_bin_file "$REPO_ROOT/cli/lyricwallctl" "$BIN_DIR/lyricwallctl"
        install_bin_file "$REPO_ROOT/cli/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl"
        install_bin_file "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyricwall-gui"
        install -m 755 "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper-gui"
        install_bin_file "$REPO_ROOT/cli/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper"
        chmod +x "$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper" "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl"
        PYTHON_PATH="/usr/bin/python3"
        if [[ -x "$VENV_DIR/bin/python3" ]]; then
            PYTHON_PATH="$VENV_DIR/bin/python3"
        fi
        for b in "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl" "$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper"; do
            sed -i "1s|#!.*|#!$PYTHON_PATH|" "$b"
        done
        PATHS_CREATED+=("$BIN_DIR/lyricwall-gui" "$BIN_DIR/lyrical-wallpaper" "$BIN_DIR/lyricwallctl" "$BIN_DIR/lyrical-wallpaper-ctl")

        ensure_dir "$DATA_HOME/applications"
        cp "$REPO_ROOT/packaging/lyricwall.desktop" "$DATA_HOME/applications/lyricwall.desktop"
        PATHS_CREATED+=("$DATA_HOME/applications/lyricwall.desktop")

        ensure_dir "$DATA_HOME/icons/hicolor/scalable/apps"
        cp "$REPO_ROOT/packaging/lyricwall.svg" "$DATA_HOME/icons/hicolor/scalable/apps/lyricwall.svg"
        PATHS_CREATED+=("$DATA_HOME/icons/hicolor/scalable/apps/lyricwall.svg")

        if command -v kbuildsycoca6 >/dev/null 2>&1; then
            kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
        fi

        chmod +x "$CLI_DEST"
        PATHS_CREATED+=("$CLI_DEST")
    fi
fi

has_kpackagetool6() {
    if command -v kpackagetool6 >/dev/null 2>&1; then
        return 0
    fi
    echo "[info] kpackagetool6 not found; skipping KPackage registration."
    return 1
}

# 4. Wallpaper component
if has_component "wallpaper"; then
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[dry-run] Would install Plasma/Wallpaper from $REPO_ROOT/plasma/wallpaper"
    else
        ensure_dir "$DATA_HOME/plasma/wallpapers"
        if has_kpackagetool6; then
            if XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Wallpaper -s com.lyricwall.wallpaper >/dev/null 2>&1; then
                XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Wallpaper -u "$REPO_ROOT/plasma/wallpaper"
                record_cmd "kpackagetool6 -t Plasma/Wallpaper -u $REPO_ROOT/plasma/wallpaper"
            else
                XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Wallpaper -i "$REPO_ROOT/plasma/wallpaper"
                record_cmd "kpackagetool6 -t Plasma/Wallpaper -i $REPO_ROOT/plasma/wallpaper"
            fi
        fi
        KPACKAGES+=("Plasma/Wallpaper:com.lyricwall.wallpaper")
        PATHS_CREATED+=("$DATA_HOME/plasma/wallpapers/com.lyricwall.wallpaper")
    fi
fi

# 5. Controls plasmoid component
if has_component "controls"; then
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[dry-run] Would install Plasma/Applet from $REPO_ROOT/plasma/controls"
    else
        ensure_dir "$DATA_HOME/plasma/plasmoids"
        if has_kpackagetool6; then
            if XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Applet -s com.lyricwall.controls >/dev/null 2>&1; then
                XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Applet -u "$REPO_ROOT/plasma/controls"
                record_cmd "kpackagetool6 -t Plasma/Applet -u $REPO_ROOT/plasma/controls"
            else
                XDG_DATA_HOME="$DATA_HOME" kpackagetool6 -t Plasma/Applet -i "$REPO_ROOT/plasma/controls"
                record_cmd "kpackagetool6 -t Plasma/Applet -i $REPO_ROOT/plasma/controls"
            fi
        fi
        KPACKAGES+=("Plasma/Applet:com.lyricwall.controls")
        PATHS_CREATED+=("$DATA_HOME/plasma/plasmoids/com.lyricwall.controls")
    fi
fi

# 6. Write manifest.json
if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] Would write manifest to $MANIFEST_FILE"
    exit 0
fi

PATHS_CREATED+=("$MANIFEST_FILE")

/usr/bin/python3 - "$MANIFEST_FILE" <<PYEOF
import json, time
from pathlib import Path

def split_lines(val):
    return [x for x in val.splitlines() if x]

kpkgs = []
for item in split_lines("""$(printf '%s\n' ${KPACKAGES[@]+"${KPACKAGES[@]}"})"""):
    t, pkg_id = item.split(":", 1)
    kpkgs.append({"type": t, "id": pkg_id})

manifest = {
    "version": "0.1.0",
    "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "home": """$HOME""",
    "data_dir": """$LYRICWALL_DATA""",
    "config_dir": """$LYRICWALL_CONFIG""",
    "cache_dir": """$LYRICWALL_CACHE""",
    "cli_path": """$CLI_DEST""",
    "systemd_unit": """$UNIT_DEST""" if """$(has_component daemon && echo yes || echo no)""" == "yes" else None,
    "previous_wallpaper_file": """$PREV_WP_FILE""",
    "components": [c.strip() for c in """$COMPONENTS""".split(",") if c.strip()],
    "kpackages": kpkgs,
    "paths_created": split_lines("""$(printf '%s\n' ${PATHS_CREATED[@]+"${PATHS_CREATED[@]}"})"""),
    "dirs_created_if_new": split_lines("""$(printf '%s\n' ${CREATED_DIRS[@]+"${CREATED_DIRS[@]}"})"""),
    "commands_run": split_lines("""$(printf '%s\n' ${COMMANDS_RUN[@]+"${COMMANDS_RUN[@]}"})"""),
    "apt_packages": {
        "present": """${PRESENT_APT[*]:-}""".split(),
        "missing": """${MISSING_APT[*]:-}""".split(),
        "added_by_installer": [],
    },
}

import sys
Path(sys.argv[1]).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
PYEOF

if [[ -x "$CLI_DEST" ]]; then
    "$CLI_DEST" seed-fallback || true
fi

echo "[ok] Installed LyricalWallpaper. Manifest written to $MANIFEST_FILE"
