"""场景页 — 场景卡片，每个可编辑、重新生成、删除."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea,
)


class ScenePage(QWidget):
    """Page 4: 场景卡片 — 每个场景可编辑、重新生成、删除."""

    scene_regen = Signal(str)
    scene_edit = Signal(str)
    scene_delete = Signal(str)
    regenerate_all = Signal()
    proceed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("讲解场景")
        title.setStyleSheet("QLabel { font-size: 20px; font-weight: bold; }")
        header.addWidget(title)
        header.addStretch()
        self._regen_all_btn = QPushButton("全部重新生成")
        self._regen_all_btn.clicked.connect(lambda: self.regenerate_all.emit())
        header.addWidget(self._regen_all_btn)
        layout.addLayout(header)

        self._count_label = QLabel()
        self._count_label.setStyleSheet("QLabel { color: #8b8b9e; }")
        layout.addWidget(self._count_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._grid_widget = QWidget()
        self._grid_layout = QVBoxLayout(self._grid_widget)
        self._grid_layout.setSpacing(8)
        self._grid_layout.addStretch()
        scroll.setWidget(self._grid_widget)
        layout.addWidget(scroll)

        self._proceed_btn = QPushButton("预览并导出 →")
        self._proceed_btn.setMinimumHeight(36)
        self._proceed_btn.clicked.connect(lambda: self.proceed.emit())
        layout.addWidget(self._proceed_btn)

    def show_scenes(self, scenes):
        self._clear_grid()
        from src.ui.widgets.scene_card import SceneCard

        total_dur = 0
        for s in scenes:
            card = SceneCard(
                s.scene_id, s.title, s.narration,
                s.estimated_duration, len(s.evidence_refs),
            )
            card.regenerate.connect(lambda sid: self.scene_regen.emit(sid))
            card.edit.connect(lambda sid: self.scene_edit.emit(sid))
            card.delete.connect(lambda sid: self.scene_delete.emit(sid))
            self._grid_layout.insertWidget(self._grid_layout.count() - 1, card)
            total_dur += s.estimated_duration

        self._count_label.setText(f"{len(scenes)} 个场景 · 共 {total_dur}s")

    def _clear_grid(self):
        while self._grid_layout.count() > 1:
            item = self._grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
