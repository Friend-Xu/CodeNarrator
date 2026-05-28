"""阶段导航侧边栏 — 底部含设置和主题按钮."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
)


STAGES = [
    ("source", "输入", "输入仓库地址并配置"),
    ("understand", "分析", "AI 理解代码库"),
    ("plan", "大纲", "章节规划与结构"),
    ("build", "场景", "逐场景内容生成"),
    ("assemble", "渲染", "组装与导出"),
]


class CheckpointSidebar(QWidget):
    """左侧阶段导航栏."""

    stage_clicked = Signal(str)
    settings_clicked = Signal()
    theme_toggled = Signal()

    def __init__(self, parent=None, dark_mode=True):
        super().__init__(parent)
        self.setFixedWidth(200)
        self.setObjectName("checkpoint_sidebar")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(2)

        title = QLabel("工作流")
        title.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; color: #e4e4ec; }")
        layout.addWidget(title)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("QFrame { color: #2a2a38; max-height: 1px; }")
        layout.addWidget(sep)
        layout.addSpacing(8)

        self._buttons: dict[str, QPushButton] = {}
        self._done_stages: set[str] = set()

        for stage_id, label, desc in STAGES:
            btn = QPushButton(f"  ○  {label}")
            btn.setFlat(True)
            btn.setToolTip(desc)
            btn.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    padding: 10px 12px;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    font-size: 13px;
                    color: #8b8b9e;
                }
                QPushButton:hover {
                    background-color: #1a1a22;
                    border-color: #2a2a38;
                    color: #e4e4ec;
                }
                QPushButton[active="true"] {
                    background-color: #1a1a22;
                    border-color: #c4a35a;
                    color: #c4a35a;
                    font-weight: bold;
                }
                QPushButton[done="true"] {
                    color: #e4e4ec;
                }
            """)
            btn.clicked.connect(lambda checked, s=stage_id: self.stage_clicked.emit(s))
            layout.addWidget(btn)
            self._buttons[stage_id] = btn

        layout.addStretch()

        # ── 底部分隔 + 设置 / 主题按钮 ──────────
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("QFrame { color: #2a2a38; max-height: 1px; }")
        layout.addWidget(sep2)
        layout.addSpacing(4)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(4, 0, 4, 0)

        self._settings_btn = QPushButton("⚙")
        self._settings_btn.setFixedSize(32, 32)
        self._settings_btn.setToolTip("设置")
        self._settings_btn.setStyleSheet("""
            QPushButton { font-size: 16px; padding: 2px; border-radius: 16px; }
        """)
        self._settings_btn.clicked.connect(lambda: self.settings_clicked.emit())
        bottom.addWidget(self._settings_btn)

        bottom.addStretch()

        self._theme_icon = "☀" if dark_mode else "🌙"
        self._theme_btn = QPushButton(self._theme_icon)
        self._theme_btn.setFixedSize(32, 32)
        self._theme_btn.setToolTip("切换主题")
        self._theme_btn.setStyleSheet("""
            QPushButton { font-size: 16px; padding: 2px; border-radius: 16px; }
        """)
        self._theme_btn.clicked.connect(lambda: self.theme_toggled.emit())
        bottom.addWidget(self._theme_btn)

        layout.addLayout(bottom)

    def update_theme_icon(self, dark_mode: bool):
        self._theme_btn.setText("☀" if dark_mode else "🌙")

    def set_active_stage(self, stage_id: str):
        for sid, btn in self._buttons.items():
            btn.setProperty("active", sid == stage_id)
            btn.setProperty("done", sid in self._done_stages)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            prefix = "●" if sid == stage_id else ("✓" if sid in self._done_stages else "○")
            label_map = {s[0]: s[1] for s in STAGES}
            btn.setText(f"  {prefix}  {label_map.get(sid, sid)}")

    def mark_done(self, stage_id: str):
        self._done_stages.add(stage_id)
        if stage_id in self._buttons:
            btn = self._buttons[stage_id]
            btn.setProperty("done", True)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            label_map = {s[0]: s[1] for s in STAGES}
            btn.setText(f"  ✓  {label_map.get(stage_id, stage_id)}")
