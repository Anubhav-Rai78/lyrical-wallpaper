"""Standalone preview script for LyricWall Phase 5 wallpaper QML."""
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

    def capture_screenshot(filename: str, state_name: str, privacy: bool, time_val: float, debug: bool) -> str:
        if root_obj:
            root_obj.setProperty("wallpaperState", state_name)
            root_obj.setProperty("privacyMode", privacy)
            root_obj.setProperty("playbackTime", time_val)
            root_obj.setProperty("debugOverlay", debug)
        
        app.processEvents()
        time.sleep(0.4)
        app.processEvents()

        image = view.grabWindow()
        out_path = previews_dir / filename
        image.save(str(out_path), "PNG")
        print(f"[ok] Saved preview screenshot: {out_path}")
        return str(out_path)

    # 1. Settled frame
    settled_path = capture_screenshot("preview_settled.png", "LIVE", False, 12.0, False)
    
    # 2. Transition frame (mid-way between timestamps 12.0 and 15.0 -> 13.5)
    capture_screenshot("preview_transition.png", "LIVE", False, 13.5, False)

    # 3. Debug overlay frame
    capture_screenshot("preview_debug.png", "LIVE", False, 12.0, True)

    # 4. Side-by-side comparison of render vs mockup
    mockup_path = Path("/home/anubhav/Desktop/ABCD ABCD ABCD ABCD ABCD ABCD.png")
    if mockup_path.exists() and Path(settled_path).exists():
        im_render = Image.open(settled_path).convert("RGB")
        im_mockup = Image.open(mockup_path).convert("RGB").resize(im_render.size)
        
        # Create side-by-side image (width * 2, height)
        w, h = im_render.size
        side_by_side = Image.new("RGB", (w * 2, h))
        side_by_side.paste(im_mockup, (0, 0))
        side_by_side.paste(im_render, (w, 0))
        
        sbs_path = previews_dir / "preview_side_by_side.png"
        side_by_side.save(str(sbs_path))
        print(f"[ok] Saved side-by-side comparison: {sbs_path}")

    print("[ok] All previews generated successfully.")
    return 0

if __name__ == "__main__":
    sys.exit(main())

