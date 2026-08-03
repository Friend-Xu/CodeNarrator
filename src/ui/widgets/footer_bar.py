"""Footer bar: log terminal + quick actions. Matches UI mockup."""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
)
from src.ui.widgets.log_panel import LogPanel


class FooterBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(160)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        # Log terminal
        log_wrap = QWidget()
        log_wrap.setStyleSheet("background:#F5F2ED; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(log_wrap)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        log_hdr = QLabel("  Logs")
        log_hdr.setFixedHeight(28)
        log_hdr.setStyleSheet("font-weight:700; font-size:12px; border:none; border-bottom:1px solid #E5E0D5;")
        ll.addWidget(log_hdr)
        self._log = LogPanel()
        ll.addWidget(self._log)
        layout.addWidget(log_wrap, stretch=3)

        # Quick actions
        acts = QWidget()
        acts.setStyleSheet("background:#F5F2ED; border:1px solid #E5E0D5; border-radius:8px;")
        al = QVBoxLayout(acts)
        al.setContentsMargins(12, 8, 12, 8)
        al.setSpacing(8)
        al.addWidget(QLabel("快捷操作"))
        self._run_btn = QPushButton("运行当前")
        self._run_btn.setObjectName("primaryBtn")
        self._next_btn = QPushButton("下一步")
        self._refresh_btn = QPushButton("刷新")
        al.addWidget(self._run_btn)
        al.addWidget(self._next_btn)
        al.addWidget(self._refresh_btn)
        al.addStretch()
        layout.addWidget(acts)

    @property
    def log(self): return self._log
    @property
    def run_btn(self): return self._run_btn
    @property
    def next_btn(self): return self._next_btn
    @property
    def refresh_btn(self): return self._refresh_btn
