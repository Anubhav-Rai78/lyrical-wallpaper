#!/usr/bin/env bash
set -euo pipefail
MODE="${1:-gta6}"
if [[ "$MODE" != "gta6" && "$MODE" != "classic" ]]; then
    echo "Usage: ./switch_theme.sh [gta6|classic]"
    exit 1
fi
mkdir -p ~/.config/lyricwall
printf '[General]\npreset=%s\n' "$MODE" > ~/.config/lyricwall/theme.ini
rm -rf ~/.cache/plasmashell/qmlcache/*
printf 'y\n' | ./install.sh >/dev/null
systemctl --user restart plasma-plasmashell
echo "Switched LyricWall theme preset to: $MODE"
