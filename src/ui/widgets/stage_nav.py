"""Sidebar: 5 nav items + project info footer. Matches UI mockup."""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QComboBox, QPushButton,
)
from PySide6.QtCore import Signal, Qt

NAV_ITEMS = [
    ("源文件", "source"),
    ("内容审计", "source"),
    ("大纲规划", "planning"),
    ("分镜编排", "storyboard"),
    ("内容富集", "enrich"),
    ("章节生成", "chapters"),
    ("导出", "export"),
]


class StageNav(QWidget):
    page_selected = Signal(str)
    workspace_opened = Signal()
    project_changed = Signal(str)  # 切换项目 → workspace 路径

    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(230)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        logo = QLabel("CodeNarrator")
        logo.setObjectName("logoText")
        logo.setContentsMargins(16, 14, 16, 14)
        layout.addWidget(logo)

        self._list = QListWidget()
        self._list.setObjectName("navList")
        for label, key in NAV_ITEMS:
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, key)
            self._list.addItem(item)
        self._list.setCurrentRow(0)
        self._list.currentRowChanged.connect(
            lambda i: self.page_selected.emit(NAV_ITEMS[i][1]))
        layout.addWidget(self._list)

        layout.addStretch()

        footer = QWidget()
        footer.setStyleSheet("border-top: 1px solid #E5E0D5; padding: 12px 14px;")
        fl = QVBoxLayout(footer)
        fl.setSpacing(8)

        pl = QLabel("PROJECT")
        pl.setObjectName("projectLabel")
        fl.addWidget(pl)
        self._project_combo = QComboBox()
        self._project_combo.addItem("(no project)")
        self._project_combo.currentIndexChanged.connect(self._on_project_changed)
        fl.addWidget(self._project_combo)

        self._workspace_label = QLabel("")
        self._workspace_label.setWordWrap(True)
        fl.addWidget(self._workspace_label)

        btn = QPushButton("打开工作目录")
        btn.clicked.connect(lambda: self.workspace_opened.emit())
        fl.addWidget(btn)

        ver = QLabel("v0.3.0")
        ver.setStyleSheet("color: #AAA59D; font-size: 10px;")
        fl.addWidget(ver)

        layout.addWidget(footer)

    def _on_project_changed(self, idx):
        ws = self._project_combo.itemData(idx, Qt.UserRole) or ""
        if ws:
            self.project_changed.emit(ws)

    def set_project(self, name: str, workspace: str = ""):
        for i in range(self._project_combo.count()):
            if self._project_combo.itemText(i) == name:
                self._project_combo.setItemData(i, workspace, Qt.UserRole)
                self._project_combo.setCurrentIndex(i)
                self._workspace_label.setText(workspace)
                return
        self._project_combo.insertItem(0, name)
        self._project_combo.setItemData(0, workspace, Qt.UserRole)
        self._project_combo.setCurrentIndex(0)
        self._workspace_label.setText(workspace)
