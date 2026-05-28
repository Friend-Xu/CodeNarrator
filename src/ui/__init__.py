"""CodeNarrator UI — AI Presentation Studio."""

import sys

from PySide6.QtWidgets import QApplication

from src.ui.theme import DARK_QSS, LIGHT_QSS
from src.ui.app import MainWindow
from src.config import load_config


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    cfg = load_config()
    is_dark = cfg.get("ui_theme", "dark") == "dark"
    app.setStyleSheet(DARK_QSS if is_dark else LIGHT_QSS)

    window = MainWindow(light_qss=LIGHT_QSS, dark_qss=DARK_QSS)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
