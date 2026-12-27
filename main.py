import sys
import os

from PySide6 import QtWebEngineWidgets  # noqa: F401  (must load before QApplication)
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from mainwindow import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FT-891 Commander")
    app.setStyle("Fusion")

    # Custom application icon (appears in taskbar + title bar)
    icon_path = os.path.join(os.path.dirname(__file__), "images", "ft891_commander.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    else:
        print(f"Warning: icon not found at {icon_path}")

    win = MainWindow(app)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()