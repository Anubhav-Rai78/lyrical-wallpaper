"""Entrypoint for lyricwalld (daemon + silent/audio player + WebSocket + HTTP API)."""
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
    if getattr(player, "audio_enabled", False):
        if not player.start_daemon():
            logger.warning("Audio enabled at startup, but mpv did not start; continuing in silent lyrics mode.")
    else:
        logger.info("Starting lyricwalld in silent lyrics mode (audio disabled by default).")

    server = WebSocketSnapshotServer(player=player)
    await server.start()

    try:
        from lyricwalld.config import load_config
        saved_pl = str(load_config().get("last_playlist_url") or "").strip()
        if saved_pl:
            await asyncio.to_thread(player.load_playlist, saved_pl)
            await server.broadcast_now()
    except Exception as exc:
        logger.warning("Startup playlist autoload skipped: %s", exc)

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

    logger.info("lyricwalld %s started with WebSocket + HTTP API server.", __version__)

    while not stopping:
        if hasattr(player, "tick"):
            try:
                await asyncio.to_thread(player.tick)
            except Exception as exc:
                logger.debug("Player tick error: %s", exc)
        await asyncio.sleep(0.25 if getattr(player, 'playing', False) else 1.0)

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
