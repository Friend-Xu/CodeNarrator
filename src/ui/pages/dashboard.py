"""Dashboard page — project overview."""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGroupBox, QGridLayout,
)
from PySide6.QtCore import Qt
from src.controller import PipelineController


class DashboardPage(QWidget):
    def __init__(self, controller: PipelineController):
        super().__init__()
        self._ctrl = controller
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Project Overview")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        grp = QGroupBox("Pipeline Status")
        g = QGridLayout(grp)
        g.setSpacing(8)
        self._labels = {}
        for row, (key, label) in enumerate([
            ("project", "Project"), ("stage", "Stage"),
            ("is_busy", "Running"), ("selected_node", "Selected Node"),
            ("completed", "Completed"),
        ]):
            g.addWidget(QLabel(label + ":"), row, 0)
            val = QLabel("---")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(val, row, 1)
            self._labels[key] = val
        layout.addWidget(grp)

        out = QGroupBox("Output Paths")
        og = QGridLayout(out)
        og.setSpacing(8)
        self._out_labels = {}
        for row, (key, label) in enumerate([
            ("chapters", "Chapters"), ("video", "Video"),
            ("project_ir", "Project IR"), ("scene_plan", "Scene Plan"),
        ]):
            og.addWidget(QLabel(label + ":"), row, 0)
            val = QLabel("---")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            og.addWidget(val, row, 1)
            self._out_labels[key] = val
        layout.addWidget(out)
        layout.addStretch()

    def refresh(self):
        s = self._ctrl.status()
        self._labels["project"].setText(s.project_id or "---")
        self._labels["stage"].setText(s.stage)
        self._labels["is_busy"].setText("Yes" if s.is_busy else "No")
        self._labels["selected_node"].setText(s.selected_node or "---")
        self._labels["completed"].setText(", ".join(s.completed_stages) or "---")
        for key, label in self._out_labels.items():
            label.setText(s.output_paths.get(key, "---") or "---")
