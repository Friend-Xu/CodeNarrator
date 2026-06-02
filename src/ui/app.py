"""CodeNarrator GUI — daemon process hosting the workbench + HTTP API.

Start with:
    python -c "from src.ui import main; main()"
"""

import sys
from PySide6.QtWidgets import QApplication
from src.controller import PipelineController
from src.ui.main_window import MainWindow
from src.ui.theme import QSS
from src.ui.api import start_server


def main():
    ctrl = PipelineController()

    start_server(ctrl, port=18999)
    print("HTTP API listening on http://127.0.0.1:18999")

    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)

    window = MainWindow(ctrl)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
