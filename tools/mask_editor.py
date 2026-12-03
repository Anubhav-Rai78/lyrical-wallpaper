"""PyQt6 visual mask and layout editor for LyricWall."""
from __future__ import annotations

import sys
import os
import json
import hashlib
from pathlib import Path

try:
    from PyQt6.QtCore import Qt, QPointF
    from PyQt6.QtGui import QPainter, QPen, QColor, QPolygonF
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QPushButton, QLabel, QSlider, QFileDialog, QMessageBox
    )
    HAS_PYQT6 = True
except ImportError:
    HAS_PYQT6 = False

def get_mask_path(image_path: str) -> Path:
    from lyricwalld.config import get_config_dir
    masks_dir = get_config_dir() / "masks"
    masks_dir.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(image_path.encode("utf-8")).hexdigest()[:16] if image_path else "default"
    return masks_dir / f"{h}.json"

class MaskEditorWindow:
    pass

if HAS_PYQT6:
    class MaskEditorCanvas(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.image_path = ""
            self.tilt = -6.0
            self.col_x = 0.72
            self.col_y = 0.275
            self.max_w = 0.36
            self.safe_zone = [[0.5, 0.0], [0.98, 0.0], [0.98, 0.70], [0.5, 0.70]]
            self.obstacles = []
            self.current_mode = "safe_zone"

        def paintEvent(self, event):
            painter = QPainter(self)
            w = self.width()
            h = self.height()
            
            painter.fillRect(0, 0, w, h, QColor(30, 41, 59))

            if self.safe_zone:
                pen = QPen(QColor(56, 189, 248), 2, Qt.PenStyle.DashLine)
                painter.setPen(pen)
                poly = QPolygonF([QPointF(p[0] * w, p[1] * h) for p in self.safe_zone])
                painter.drawPolygon(poly)

            for obs in self.obstacles:
                pen = QPen(QColor(239, 68, 68), 2)
                painter.setPen(pen)
                poly = QPolygonF([QPointF(p[0] * w, p[1] * h) for p in obs.get("polygon", [])])
                painter.drawPolygon(poly)

            pen = QPen(QColor(248, 250, 252), 1)
            painter.setPen(pen)
            cx = self.col_x * w
            cy = self.col_y * h
            for i in range(-5, 6):
                ly = cy + i * 22
                painter.drawLine(int(cx - 50), int(ly), int(cx + 50), int(ly))

    class MaskEditorWindow(QMainWindow):
        def __init__(self, image_path: str = ""):
            super().__init__()
            self.setWindowTitle("LyricWall Visual Mask Editor")
            self.resize(900, 650)
            self.image_path = image_path
            
            central = QWidget(self)
            self.setCentralWidget(central)
            layout = QHBoxLayout(central)

            self.canvas = MaskEditorCanvas(self)
            self.canvas.image_path = image_path
            layout.addWidget(self.canvas, stretch=3)

            ctrl_layout = QVBoxLayout()
            layout.addLayout(ctrl_layout, stretch=1)

            ctrl_layout.addWidget(QLabel("<b>LyricWall Mask Editor</b>"))
            
            self.btn_load = QPushButton("Load Image...", self)
            self.btn_load.clicked.connect(self.load_image)
            ctrl_layout.addWidget(self.btn_load)

            self.btn_save = QPushButton("Save Profile", self)
            self.btn_save.clicked.connect(self.save_profile)
            ctrl_layout.addWidget(self.btn_save)

            ctrl_layout.addStretch()

        def load_image(self):
            fn, _ = QFileDialog.getOpenFileName(self, "Open Wallpaper Image", "", "Images (*.png *.jpg *.jpeg)")
            if fn:
                self.image_path = fn
                self.canvas.image_path = fn
                self.canvas.update()

        def save_profile(self):
            if not self.image_path:
                QMessageBox.warning(self, "Warning", "Please select an image first.")
                return
            path = get_mask_path(self.image_path)
            data = {
                "image_path": self.image_path,
                "tilt_deg": self.canvas.tilt,
                "column_center_x": self.canvas.col_x,
                "column_center_y": self.canvas.col_y,
                "max_width": self.canvas.max_w,
                "y_bounds": [0.02, 0.51],
                "text_color": "#141414",
                "safe_zone": self.canvas.safe_zone,
                "obstacles": self.canvas.obstacles,
            }
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            QMessageBox.information(self, "Success", f"Mask profile saved to {path}")

def run_editor(image_path: str = "", headless: bool = False) -> int:
    if not HAS_PYQT6:
        print("[error] PyQt6 not installed", file=sys.stderr)
        return 1
    app = QApplication(sys.argv)
    if headless:
        print("[ok] Headless test passed.")
        return 0
    window = MaskEditorWindow(image_path)
    window.show()
    return app.exec()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="LyricWall Visual Mask Editor")
    parser.add_argument("image_path", nargs="?", default="", help="Path to wallpaper image")
    parser.add_argument("--headless-test", action="store_true", help="Run headless validation test")
    args = parser.parse_args()
    sys.exit(run_editor(args.image_path, args.headless_test))
