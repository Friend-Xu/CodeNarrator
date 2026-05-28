"""大纲页 — 章节列表，支持删除和重新生成."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea,
)

from src.ui.widgets.chapter_card import ChapterCard


class OutlinePage(QWidget):
    """Page 3: 章节列表 — 删除、重新生成."""

    regenerate = Signal()
    proceed = Signal()
    chapter_deleted = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("章节大纲")
        title.setStyleSheet("QLabel { font-size: 20px; font-weight: bold; }")
        header.addWidget(title)
        header.addStretch()
        self._regen_btn = QPushButton("AI 重新生成")
        self._regen_btn.clicked.connect(lambda: self.regenerate.emit())
        header.addWidget(self._regen_btn)
        layout.addLayout(header)

        self._duration_label = QLabel()
        self._duration_label.setStyleSheet("QLabel { color: #8b8b9e; }")
        layout.addWidget(self._duration_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._list_widget = QWidget()
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setSpacing(6)
        self._list_layout.addStretch()
        scroll.setWidget(self._list_widget)
        layout.addWidget(scroll)

        self._proceed_btn = QPushButton("确认并继续 →")
        self._proceed_btn.setMinimumHeight(36)
        self._proceed_btn.clicked.connect(lambda: self.proceed.emit())
        layout.addWidget(self._proceed_btn)

    def show_outline(self, outline):
        self._clear_list()
        total = 0
        for i, ch in enumerate(outline.chapters):
            card = ChapterCard(ch.title, ch.goal, ch.estimated_duration, i)
            card.delete.connect(lambda title, idx=i: self.chapter_deleted.emit(idx))
            self._list_layout.insertWidget(self._list_layout.count() - 1, card)
            total += ch.estimated_duration
        self._duration_label.setText(f"{len(outline.chapters)} 章 · 共 {total}s")

    def _clear_list(self):
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
