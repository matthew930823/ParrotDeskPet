from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from config import ASSETS_DIR
from pet_window import DesktopPetWindow


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("ParrotDeskPet")

    ico_path = ASSETS_DIR / "app_icon.ico"
    if ico_path.exists():
        app.setWindowIcon(QIcon(str(ico_path)))

    win = DesktopPetWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
