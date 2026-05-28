"""场景卡片."""

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
)


class SceneCard(QFrame):
    """场景卡片：标题、旁白摘要、时长、操作按钮."""

    regenerate = Signal(str)
    edit = Signal(str)
    delete = Signal(str)

    def __init__(self, scene_id: str, title: str, narration: str,
                 duration: int, evidence_count: int, parent=None):
        super().__init__(parent)
        self._scene_id = scene_id
        self.setObjectName("scene_card")
        self.setStyleSheet("""
            QFrame#scene_card {
                background-color: #1a1a22;
                border: 1px solid #2a2a38;
                border-radius: 6px;
                padding: 12px;
            }
            QFrame#scene_card:hover {
                border-color: #c4a35a;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        header = QHBoxLayout()
        scene_label = QLabel(f"[{scene_id}]")
        scene_label.setStyleSheet("QLabel { color: #c4a35a; font-weight: bold; font-size: 12px; }")
        header.addWidget(scene_label)
        title_label = QLabel(title)
        title_label.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; }")
        title_label.setWordWrap(True)
        header.addWidget(title_label, 1)
        dur = QLabel(f"{duration}秒")
        dur.setStyleSheet("QLabel { color: #8b8b9e; font-size: 11px; }")
        header.addWidget(dur)
        layout.addLayout(header)

        preview = narration[:120] + "..." if len(narration) > 120 else narration
        narr_label = QLabel(preview)
        narr_label.setWordWrap(True)
        narr_label.setStyleSheet("QLabel { color: #8b8b9e; font-size: 12px; }")
        layout.addWidget(narr_label)

        footer = QHBoxLayout()
        ev_label = QLabel(f"{evidence_count} 个引用")
        ev_label.setStyleSheet("QLabel { color: #8b7340; font-size: 11px; }")
        footer.addWidget(ev_label)
        footer.addStretch()

        edit_btn = QPushButton("编辑")
        edit_btn.setStyleSheet("QPushButton { padding: 4px 12px; font-size: 11px; }")
        edit_btn.clicked.connect(lambda: self.edit.emit(self._scene_id))
        footer.addWidget(edit_btn)

        regen_btn = QPushButton("重新生成")
        regen_btn.setStyleSheet("QPushButton { padding: 4px 12px; font-size: 11px; }")
        regen_btn.clicked.connect(lambda: self.regenerate.emit(self._scene_id))
        footer.addWidget(regen_btn)

        del_btn = QPushButton("删除")
        del_btn.setStyleSheet("QPushButton { padding: 4px 12px; font-size: 11px; }")
        del_btn.clicked.connect(lambda: self.delete.emit(self._scene_id))
        footer.addWidget(del_btn)

        layout.addLayout(footer)
