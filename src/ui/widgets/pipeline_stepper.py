"""管线 stepper — 7-stage horizontal progress bar with overall progress."""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QProgressBar
from PySide6.QtCore import Qt, Signal

STAGES = [
    ("normalize", "源文件"),
    ("content_audit", "内容审计"),
    ("plan_axes", "大纲规划"),
    ("compile_storyboard", "分镜编排"),
    ("enrich_content", "内容富集"),
    ("generate_chapters", "章节生成"),
    ("generate_audio", "生成音频"),
    ("render_video", "渲染视频"),
    ("validate", "验证"),
]


class PipelineStepper(QWidget):
    stage_clicked = Signal(str)
    stage_keys = [s[0] for s in STAGES]

    def __init__(self):
        super().__init__()
        self.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        self._btns = []
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 12)
        outer.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        hdr.addWidget(QLabel("管线"))
        self._progress_bar = QProgressBar()
        self._progress_bar.setMaximum(len(STAGES))
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(6)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setStyleSheet(
            "QProgressBar{background:#F0EDE8; border:none; border-radius:3px;}"
            "QProgressBar::chunk{background:#B08D57; border-radius:3px;}")
        hdr.addWidget(self._progress_bar, stretch=1)
        hdr.addWidget(QLabel("click a stage to view"))
        outer.addLayout(hdr)

        row = QWidget()
        row.setStyleSheet("border:none;")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(4, 8, 4, 4)
        layout.setSpacing(4)

        for i, (key, label) in enumerate(STAGES):
            btn = QPushButton(f" {i+1}  {label.replace(chr(10), ' ')}")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton{background:#F0EDE8; color:#8B7E6A; border:none; "
                "border-radius:6px; padding:6px 10px; font-size:10px; text-align:center;}"
                "QPushButton:hover{background:#E8DFD0; color:#2C2416;}")
            btn.clicked.connect(lambda checked, k=key: self.stage_clicked.emit(k))
            self._btns.append(btn)
            layout.addWidget(btn)

        outer.addWidget(row)

    def set_state(self, current: str, completed: set):
        self._progress_bar.setValue(len(completed))
        for i, key in enumerate(self.stage_keys):
            if key in completed:
                self._btns[i].setStyleSheet(
                    "QPushButton{background:#A8C8A8; color:#FFF; border:none; "
                    "border-radius:6px; padding:6px 10px; font-size:10px;}")
            elif key == current:
                self._btns[i].setStyleSheet(
                    "QPushButton{background:#2563EB; color:#FFF; border:none; "
                    "border-radius:6px; padding:6px 10px; font-size:10px; font-weight:600;}")
            else:
                self._btns[i].setStyleSheet(
                    "QPushButton{background:#F0EDE8; color:#8B7E6A; border:none; "
                    "border-radius:6px; padding:6px 10px; font-size:10px;}"
                    "QPushButton:hover{background:#E8DFD0; color:#2C2416;}")
