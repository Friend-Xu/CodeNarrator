"""章节卡片."""

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
)


class ChapterCard(QFrame):
    """章节卡片：拖拽手柄、标题、目标、时长."""

    delete = Signal(str)
    edit = Signal(str)

    def __init__(self, title: str, goal: str, duration: int,
                 chapter_index: int, parent=None):
        super().__init__(parent)
        self._index = chapter_index
        self.setObjectName("chapter_card")
        self.setStyleSheet("""
            QFrame#chapter_card {
                background-color: #1a1a22;
                border: 1px solid #2a2a38;
                border-radius: 6px;
                padding: 10px;
            }
            QFrame#chapter_card:hover {
                border-color: #c4a35a;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setSpacing(10)

        handle = QLabel("≡")
        handle.setStyleSheet("QLabel { color: #8b8b9e; font-size: 18px; }")
        handle.setFixedWidth(20)
        layout.addWidget(handle)

        idx = QLabel(f"第{chapter_index + 1}章")
        idx.setStyleSheet("QLabel { color: #c4a35a; font-weight: bold; font-size: 12px; }")
        idx.setFixedWidth(48)
        layout.addWidget(idx)

        content = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; }")
        content.addWidget(title_label)

        goal_label = QLabel(goal)
        goal_label.setWordWrap(True)
        goal_label.setStyleSheet("QLabel { color: #8b8b9e; font-size: 12px; }")
        content.addWidget(goal_label)
        layout.addLayout(content, 1)

        right = QVBoxLayout()
        dur = QLabel(f"{duration}秒")
        dur.setStyleSheet("QLabel { color: #8b8b9e; font-size: 11px; }")
        dur.setAlignment(Qt.AlignmentFlag.AlignRight)
        right.addWidget(dur)
        right.addStretch()

        del_btn = QPushButton("×")
        del_btn.setFixedSize(24, 24)
        del_btn.setStyleSheet("QPushButton { font-size: 14px; padding: 0; }")
        del_btn.clicked.connect(lambda: self.delete.emit(title))
        right.addWidget(del_btn)
        layout.addLayout(right)
