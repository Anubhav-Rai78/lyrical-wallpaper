"""Entrypoint for lyricwalld (daemon + silent/audio player + WebSocket + HTTP API)."""
from __future__ import annotations

import argparse
import asyncio
import logging
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from lyricwalld import __version__
from lyricwalld.player import MPVPlayer
from lyricwalld.server import WebSocketSnapshotServer

logger = logging.getLogger("lyricwalld")


def _has_maximized_window_kwin() -> bool:
    """Return True if any normal window on KDE Plasma 6 / KWin is maximized."""
    js_code = """
const wins = workspace.windowList ? workspace.windowList() : (workspace.stackingOrder || []);
let anyMax = false;
for (let i = 0; i < wins.length; i++) {
    const w = wins[i];
    if (!w || w.skipTaskbar || w.minimized) continue;
    if (w.maximizeMode > 0 || w.fullScreen === true) {
        anyMax = true;
        break;
    }
}
console.info("LYRICWALL_MAX:" + (anyMax ? "1" : "0"));
"""
    script_name = "lyricwall_max_check"
    script_path = Path(tempfile.gettempdir()) / "lyricwall_max_check.js"
    try:
        script_path.write_text(js_code, encoding="utf-8")
        subprocess.run(
            ["qdbus6", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", script_name],
            capture_output=True,
            text=True,
            timeout=2.0,
        )
        load_res = subprocess.run(
            ["qdbus6", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", str(script_path), script_name],
            capture_output=True,
            text=True,
            timeout=2.0,
        )
        if load_res.returncode != 0:
            return False
        token = [ln.strip() for ln in (load_res.stdout or "").splitlines() if ln.strip()][-1] if (load_res.stdout or "").strip() else ""
        candidates = []
        if token.startswith("/"):
            candidates.append(token)
        elif token:
            candidates.append(f"/Scripting/Script{token}")
        candidates.append(f"/Scripting/Script_{script_name}")

        ran = False
        for obj_path in candidates:
            run_res = subprocess.run(
                ["qdbus6", "org.kde.KWin", obj_path, "org.kde.kwin.Script.run"],
                capture_output=True,
                text=True,
                timeout=2.0,
            )
            if run_res.returncode == 0:
                ran = True
                time.sleep(0.06)
                subprocess.run(
                    ["qdbus6", "org.kde.KWin", obj_path, "org.kde.kwin.Script.stop"],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                )
                break
        subprocess.run(
            ["qdbus6", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", script_name],
            capture_output=True,
            text=True,
            timeout=2.0,
        )
        if not ran:
            return False

        logs = subprocess.run(
            ["journalctl", "--user", "-n", "15", "--no-pager", "-o", "cat"],
            capture_output=True,
            text=True,
            timeout=2.0,
        )
        for line in reversed((logs.stdout or "").splitlines()):
            if "LYRICWALL_MAX:1" in line:
                return True
            if "LYRICWALL_MAX:0" in line:
                return False
    except Exception:
        return False
    return False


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
    auto_max_privacy = False
    last_max_check = 0.0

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

        now_loop = asyncio.get_running_loop().time()
        if now_loop - last_max_check >= 1.5:
            last_max_check = now_loop
            try:
                is_max = await asyncio.to_thread(_has_maximized_window_kwin)
                cur_priv = bool(getattr(player, "privacy_mode", False))
                if is_max and not cur_priv and not auto_max_privacy:
                    if hasattr(player, "set_privacy"):
                        player.set_privacy(True)
                        auto_max_privacy = True
                        await server.broadcast_now()
                elif not is_max and auto_max_privacy:
                    auto_max_privacy = False
                    if cur_priv and hasattr(player, "set_privacy"):
                        player.set_privacy(False)
                        await server.broadcast_now()
            except Exception as exc:
                logger.debug("Maximized privacy check skipped: %s", exc)

        await asyncio.sleep(0.25 if getattr(player, "playing", False) else 1.0)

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
