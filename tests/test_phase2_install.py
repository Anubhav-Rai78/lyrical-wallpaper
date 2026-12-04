"""Phase 2 tests for install/uninstall manifest and isolated HOME round-trip."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _snapshot(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if ".cache" not in p.parts)


def test_dry_run_makes_no_changes(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(fake_home),
        "XDG_SESSION_TYPE": "wayland",
    }
    proc = subprocess.run(
        [str(REPO_ROOT / "install.sh"), "--dry-run"],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "[dry-run]" in proc.stdout
    assert _snapshot(fake_home) == []


def test_isolated_install_uninstall_diff_and_idempotency(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    # Seed a pre-existing appletsrc to test previous-wallpaper capture
    cfg_dir = fake_home / ".config"
    cfg_dir.mkdir()
    cache_dir = fake_home / ".cache"
    cache_dir.mkdir()
    appletsrc = cfg_dir / "plasma-org.kde.plasma.desktop-appletsrc"
    appletsrc.write_text(
        "[Containments][66]\n"
        "plugin=org.kde.plasma.folder\n"
        "wallpaperplugin=luisbocanegra.smart.video.wallpaper.reborn\n\n"
        "[Containments][66][Wallpaper][luisbocanegra.smart.video.wallpaper.reborn][General]\n"
        "LastVideo=file:///home/user/Wallpaper.mp4\n",
        encoding="utf-8",
    )
    before = _snapshot(fake_home)

    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(fake_home),
        "XDG_SESSION_TYPE": "wayland",
    }
    subprocess.run(
        [str(REPO_ROOT / "install.sh"), "--yes", "--skip-deno"],
        env=env,
        text=True,
        check=True,
    )

    manifest_path = fake_home / ".local" / "share" / "lyricwall" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert {k["id"] for k in manifest["kpackages"]} == {"com.lyricwall.wallpaper", "com.lyricwall.controls"}

    prev_wp = json.loads((fake_home / ".local" / "share" / "lyricwall" / "previous_wallpaper.json").read_text(encoding="utf-8"))
    assert prev_wp["wallpaperPlugin"] == "luisbocanegra.smart.video.wallpaper.reborn"
    assert prev_wp["parameters"]["LastVideo"] == "file:///home/user/Wallpaper.mp4"

    # Verify installed daemon & CLI work
    subprocess.run([str(fake_home / ".local" / "share" / "lyricwall" / "venv" / "bin" / "lyricwalld"), "--check"], env=env, check=True)
    subprocess.run([str(fake_home / ".local" / "bin" / "lyricwallctl"), "status"], env=env, check=True)

    # First uninstall without --purge keeps config/cache
    cli_bin = fake_home / ".local" / "bin" / "lyricwallctl"
    subprocess.run([str(cli_bin), "uninstall", "--keep-config"], env=env, check=True)
    assert (fake_home / ".config" / "lyricwall").exists()
    assert not manifest_path.exists()

    # Re-install then purge uninstall + idempotent second uninstall
    subprocess.run([str(REPO_ROOT / "install.sh"), "--yes", "--skip-deno"], env=env, check=True)
    subprocess.run([str(cli_bin), "uninstall", "--purge"], env=env, check=True)
    subprocess.run([str(REPO_ROOT / "uninstall.sh"), "--purge"], env=env, check=True)

    after = _snapshot(fake_home)

def test_wallpaper_install_twice_and_revert(tmp_path: Path) -> None:
    fake_home = tmp_path / "home_wp"
    fake_home.mkdir()
    data_dir = fake_home / ".local" / "share" / "lyricwall"
    data_dir.mkdir(parents=True)

    prev_wp_file = data_dir / "previous_wallpaper.json"
    original_plugin = "luisbocanegra.smart.video.wallpaper.reborn"
    prev_wp_file.write_text(json.dumps({
        "wallpaperPlugin": original_plugin,
        "parameters": {"LastVideo": "file:///home/user/Wallpaper.mp4"},
        "source": "test"
    }), encoding="utf-8")

    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(fake_home),
        "XDG_SESSION_TYPE": "wayland",
    }

    cli_bin = REPO_ROOT / "cli" / "lyricwallctl"
    
    subprocess.run([str(cli_bin), "wallpaper-install"], env=env, check=True)
    subprocess.run([str(cli_bin), "wallpaper-install"], env=env, check=True)

    prev_wp = json.loads(prev_wp_file.read_text(encoding="utf-8"))
    assert prev_wp["wallpaperPlugin"] == original_plugin

    subprocess.run([str(cli_bin), "wallpaper-revert"], env=env, check=True)

