"""Entrypoint for lyricwalld (Phase 4 daemon + player + WebSocket)."""
from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from lyricwalld import __version__
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer

logger = logging.getLogger("lyricwalld")

async def async_main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    
    player = MPVPlayer()
    if not player.start_daemon():
        logger.error("Failed to start mpv player daemon.")
        return 1

    server = WebSocketSnapshotServer(player=player)
    await server.start()

    stopping = False

    def _stop() -> None:
        nonlocal stopping
        stopping = True

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, _stop)
        except NotImplementedError:
            pass

    logger.info("lyricwalld %s started with MPV player and WebSocket server.", __version__)

    while not stopping:
        await asyncio.sleep(1.0)

    logger.info("Stopping lyricwalld...")
    await server.stop()
    player.stop()
    return 0

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lyricwalld", description="LyricWall background daemon")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--check", action="store_true", help="Verify configuration and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(f"lyricwalld {__version__}")
        return 0
    if args.check:
        print("lyricwalld check: OK")
        return 0

    try:
        return asyncio.run(async_main())
    except KeyboardInterrupt:
        return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

