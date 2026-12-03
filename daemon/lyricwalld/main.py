"""Entrypoint for lyricwalld (Phase 2 skeleton)."""
from __future__ import annotations

import argparse
import signal
import sys
import time

from lyricwalld import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lyricwalld", description="LyricWall background daemon")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--check", action="store_true", help="Verify configuration and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(f"lyricwalld {__version__}")
        return 0
    if args.check:
        print("lyricwalld skeleton check: OK")
        return 0

    stopping = False

    def _stop(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    print(f"lyricwalld {__version__} skeleton started (Phase 2)", flush=True)
    while not stopping:
        time.sleep(1.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
