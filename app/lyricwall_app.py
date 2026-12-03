"""LyricWall PyQt6 + QML Desktop Application."""
from __future__ import annotations
import sys
import subprocess
from pathlib import Path
from PyQt6.QtCore import QUrl, QObject, pyqtSlot, pyqtProperty
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine

class LyricWallApp(QObject):
    def __init__(self) -> None:
        super().__init__()
        self._dev_mode = False

    @pyqtProperty(bool, notify=lambda self: None)
    def developerMode(self) -> bool:
        return self._dev_mode

    @developerMode.setter
    def developerMode(self, val: bool) -> None:
        self._dev_mode = val

    @pyqtSlot(bool)
    def setDeveloperMode(self, val: bool) -> None:
        self._dev_mode = val

    @pyqtSlot(str, result=str)
    def runCliCommand(self, cmd_str: str) -> str:
        cli_path = Path(__file__).resolve().parent.parent / "cli" / "lyricwallctl"
        parts = [sys.executable, str(cli_path)] + cmd_str.split()
        try:
            res = subprocess.run(parts, capture_output=True, text=True, timeout=10)
            return res.stdout.strip() or res.stderr.strip() or "[ok]"
        except Exception as exc:
            return f"[error] {exc}"

def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setApplicationName("LyricWall")
    app.setOrganizationName("LyricWall")

    engine = QQmlApplicationEngine()
    backend = LyricWallApp()
    engine.rootContext().setContextProperty("backend", backend)

    qml_path = Path(__file__).resolve().parent / "ui" / "MainWindow.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))

    if not engine.rootObjects():
        print("[error] Failed to load MainWindow.qml", file=sys.stderr)
        return 1

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
