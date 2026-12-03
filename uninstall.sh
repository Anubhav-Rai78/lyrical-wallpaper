#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_BIN="${HOME}/.local/bin/lyricwallctl"

if [[ -x "$CLI_BIN" ]]; then
    exec "$CLI_BIN" uninstall "$@"
fi

exec /usr/bin/python3 "$REPO_ROOT/cli/lyricwallctl" uninstall "$@"
