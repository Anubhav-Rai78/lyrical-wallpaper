#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_BIN="${HOME}/.local/bin/lyricwallctl"

echo "=== Stopping LyricalWallpaper Daemon ==="
systemctl --user stop lyricwalld.service 2>/dev/null || true
systemctl --user disable lyricwalld.service 2>/dev/null || true

rm -f "${HOME}/.local/bin/lyrical-wallpaper"
rm -f "${HOME}/.local/bin/lyrical-wallpaper-ctl"
rm -f "${HOME}/.local/bin/lyrical-wallpaperd"

if [[ -x "$CLI_BIN" ]]; then
    exec "$CLI_BIN" uninstall "$@"
fi

exec /usr/bin/python3 "$REPO_ROOT/cli/lyricwallctl" uninstall "$@"


