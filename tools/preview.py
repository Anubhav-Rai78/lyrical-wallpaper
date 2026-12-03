"""Standalone preview script for LyricWall Layout Fix 4 wallpaper QML."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQuick import QQuickView
from PIL import Image

def main() -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QGuiApplication(sys.argv)

    view = QQuickView()
    
    tools_dir = Path(__file__).resolve().parent
    view.engine().addImportPath(str(tools_dir))

    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.setWidth(1920)
    view.setHeight(1200)

    qml_path = Path(__file__).resolve().parent.parent / "plasma" / "wallpaper" / "contents" / "ui" / "main.qml"
    if not qml_path.exists():
        print(f"[error] QML file not found at {qml_path}", file=sys.stderr)
        return 1

    view.setSource(QUrl.fromLocalFile(str(qml_path)))
    if view.status() == QQuickView.Status.Error:
        print(f"[error] Failed to load QML: {view.errors()}", file=sys.stderr)
        return 1

    previews_dir = Path(__file__).resolve().parent.parent / "spikes" / "previews"
    previews_dir.mkdir(parents=True, exist_ok=True)

    root_obj = view.rootObject()

    def capture_screenshot(filename: str, state_name: str, privacy: bool, time_val: float, debug: bool, fixture: bool, variant: str, progress: float = -1.0) -> str:
        if root_obj:
            root_obj.setProperty("testModeVariant", variant)
            root_obj.setProperty("wallpaperState", state_name)
            root_obj.setProperty("privacyMode", privacy)
            root_obj.setProperty("playbackTime", time_val)
            root_obj.setProperty("debugOverlay", debug)
            root_obj.setProperty("useABCDFixture", fixture)
            if progress >= 0.0:
                root_obj.setProperty("previewProgress", progress)
                root_obj.setProperty("scrollProgress", progress)
            else:
                root_obj.setProperty("previewProgress", -1.0)
                root_obj.setProperty("scrollProgress", 1.0)
        
        for _ in range(8):
            app.processEvents()
            time.sleep(0.1)

        image = view.grabWindow()
        out_path = previews_dir / filename
        image.save(str(out_path), "PNG")
        print(f"[ok] Saved preview screenshot: {out_path}")
        return str(out_path)

    # 1. ABCD Fixture vs Mockup side-by-side
    fixture_path = capture_screenshot("preview_abcd_fixture.png", "LIVE", False, 45.0, False, True, "", -1.0)
    mockup_path = Path("/home/anubhav/Pictures/Camera/ABCD_mockup.png")
    if not mockup_path.exists():
        mockup_path = Path("/home/anubhav/Desktop/ABCD ABCD ABCD ABCD ABCD ABCD.png")

    if mockup_path.exists() and Path(fixture_path).exists():
        im_render = Image.open(fixture_path).convert("RGB")
        im_mockup = Image.open(mockup_path).convert("RGB").resize(im_render.size)
        w, h = im_render.size
        side_by_side = Image.new("RGB", (w * 2, h))
        side_by_side.paste(im_mockup, (0, 0))
        side_by_side.paste(im_render, (w, 0))
        sbs_path = previews_dir / "preview_abcd_side_by_side.png"
        side_by_side.save(str(sbs_path))
        print(f"[ok] Saved ABCD side-by-side: {sbs_path}")

    # 2. Active line SHORT (2-3 words)
    capture_screenshot("preview_active_short.png", "LIVE", False, 15.0, False, False, "short_active", -1.0)

    # 3. Active line LONG (10-12 words)
    capture_screenshot("preview_active_long.png", "LIVE", False, 21.0, False, False, "long_active", -1.0)

    # 4. Mid-transition frames at fractional playback time steps
    capture_screenshot("preview_transition_p25.png", "LIVE", False, 15.0, False, False, "transition", 0.25)
    capture_screenshot("preview_transition_p50.png", "LIVE", False, 15.0, False, False, "transition", 0.50)
    capture_screenshot("preview_transition_p75.png", "LIVE", False, 15.0, False, False, "transition", 0.75)

    # 5. Song start and song end
    capture_screenshot("preview_settled_start.png", "LIVE", False, 0.0, False, False, "start_settled", -1.0)
    capture_screenshot("preview_settled_end.png", "LIVE", False, 87.0, False, False, "end_settled", -1.0)

    # 6. Debug overlay
    capture_screenshot("preview_debug.png", "LIVE", False, 45.0, True, False, "", -1.0)

    print("[ok] All Layout Fix 4 previews generated successfully.")
    return 0

if __name__ == '__main__':
    sys.exit(main())

