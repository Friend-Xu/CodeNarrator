"""日志面板 — 底部面板显示运行日志."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QTextEdit, QWidget, QVBoxLayout, QPushButton, QHBoxLayout, QLabel,
)


class LogPanel(QWidget):
    """底部日志面板."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("log_panel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 8)
        layout.setSpacing(4)

        header = QHBoxLayout()
        title = QLabel("日志")
        title.setStyleSheet("QLabel { color: #8b8b9e; font-size: 12px; }")
        header.addWidget(title)
        header.addStretch()

        self._clear_btn = QPushButton("清空")
        self._clear_btn.setFixedSize(50, 22)
        self._clear_btn.setStyleSheet("font-size: 11px; padding: 2px 8px;")
        header.addWidget(self._clear_btn)

        layout.addLayout(header)

        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.document().setMaximumBlockCount(500)
        self._text.setStyleSheet("QTextEdit { font-size: 11px; }")
        layout.addWidget(self._text)

        self._clear_btn.clicked.connect(self._text.clear)

    def append(self, message: str):
        self._text.append(message)
        scrollbar = self._text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
