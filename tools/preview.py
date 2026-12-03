"""Standalone preview script for LyricWall Phase 5 wallpaper QML."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQuick import QQuickView

def main() -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QGuiApplication(sys.argv)

    view = QQuickView()
    
    # Add mock import path for org.kde.plasma.plasmoid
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

    def capture_screenshot(state_name: str, privacy: bool, time_val: float) -> str:
        if root_obj:
            root_obj.setProperty("wallpaperState", state_name)
            root_obj.setProperty("privacyMode", privacy)
            root_obj.setProperty("playbackTime", time_val)
        
        app.processEvents()
        time.sleep(0.3)
        app.processEvents()

        image = view.grabWindow()
        out_path = previews_dir / f"preview_{'privacy' if privacy else state_name.lower()}.png"
        image.save(str(out_path), "PNG")
        print(f"[ok] Saved preview screenshot: {out_path}")
        return str(out_path)

    capture_screenshot("LIVE", False, 12.0)
    capture_screenshot("STATIC", False, 0.0)
    capture_screenshot("PRIVACY", True, 0.0)

    print("[ok] All previews generated successfully.")
    return 0

if __name__ == "__main__":
    sys.exit(main())

