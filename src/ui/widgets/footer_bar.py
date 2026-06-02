"""Footer bar: log terminal + quick actions + checkpoints. Matches UI mockup."""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QListWidget,
)
from src.ui.widgets.log_panel import LogPanel


class FooterBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(180)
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
        al.addWidget(QLabel("Quick 操作"))
        self._run_btn = QPushButton("Run Current")
        self._run_btn.setObjectName("primaryBtn")
        self._next_btn = QPushButton("Run Next")
        self._refresh_btn = QPushButton("Refresh")
        al.addWidget(self._run_btn)
        al.addWidget(self._next_btn)
        al.addWidget(self._refresh_btn)
        al.addStretch()
        layout.addWidget(acts)

        # Checkpoints
        cp_wrap = QWidget()
        cp_wrap.setStyleSheet("background:#F5F2ED; border:1px solid #E5E0D5; border-radius:8px;")
        cpl = QVBoxLayout(cp_wrap)
        cpl.setContentsMargins(0, 0, 0, 0)
        cpl.setSpacing(0)
        cp_hdr = QLabel("  Checkpoints")
        cp_hdr.setFixedHeight(28)
        cp_hdr.setStyleSheet("font-weight:700; font-size:12px; border:none; border-bottom:1px solid #E5E0D5;")
        cpl.addWidget(cp_hdr)
        self._checkpoints = QListWidget()
        self._checkpoints.setStyleSheet("QListWidget{border:none; font-size:11px;}")
        cpl.addWidget(self._checkpoints)
        layout.addWidget(cp_wrap, stretch=2)

    @property
    def log(self): return self._log
    @property
    def run_btn(self): return self._run_btn
    @property
    def next_btn(self): return self._next_btn
    @property
    def refresh_btn(self): return self._refresh_btn

    def set_checkpoints(self, items: list):
        self._checkpoints.clear()
        for text in items:
            self._checkpoints.addItem(text)
