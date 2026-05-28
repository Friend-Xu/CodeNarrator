"""输入页 — 仓库地址 + 演示设置."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QGroupBox,
)


class RepoPage(QWidget):
    """Page 1: 输入仓库地址和演示参数."""

    start_requested = Signal(dict)
    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("项目设置")
        title.setStyleSheet("QLabel { font-size: 20px; font-weight: bold; color: #e4e4ec; }")
        layout.addWidget(title)

        desc = QLabel("输入 GitHub 仓库地址，从代码库生成技术讲解内容。")
        desc.setWordWrap(True)
        desc.setStyleSheet("QLabel { color: #8b8b9e; font-size: 13px; }")
        layout.addWidget(desc)

        # ── 仓库 ────────────────────────────────────
        url_group = QGroupBox("仓库地址")
        url_layout = QVBoxLayout(url_group)
        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("https://github.com/user/repo")
        self._url_input.textChanged.connect(self._on_url_changed)
        url_layout.addWidget(self._url_input)
        layout.addWidget(url_group)

        # ── 工作目录 ─────────────────────────────────
        work_group = QGroupBox("工作目录")
        work_layout = QHBoxLayout(work_group)
        self._work_dir = QLineEdit()
        self._work_dir.setPlaceholderText("workspace/repo-name")
        work_layout.addWidget(self._work_dir, 1)
        layout.addWidget(work_group)

        # ── 演示设置 ────────────────────────────────
        cfg_group = QGroupBox("演示设置")
        cfg_layout = QVBoxLayout(cfg_group)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("受众:"))
        self._audience = QComboBox()
        self._audience.addItems(["developer", "beginner", "researcher", "investor", "product-demo"])
        row1.addWidget(self._audience)
        row1.addStretch()
        cfg_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("主题:"))
        self._theme = QComboBox()
        self._theme.addItems(["dark-tech", "light-minimal", "academic", "corporate"])
        row2.addWidget(self._theme)
        row2.addStretch()
        cfg_layout.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("语言:"))
        self._language = QComboBox()
        self._language.addItems(["zh-CN", "en-US"])
        row3.addWidget(self._language)
        row3.addStretch()
        cfg_layout.addLayout(row3)

        layout.addWidget(cfg_group)

        btn_row = QHBoxLayout()
        self._start_btn = QPushButton("开始采集与分析")
        self._start_btn.setMinimumHeight(40)
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #c4a35a;
                color: #0d0d12;
                font-weight: bold;
                font-size: 15px;
            }
            QPushButton:hover { background-color: #d4b36a; }
        """)
        self._start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(self._start_btn, 1)

        self._stop_btn = QPushButton("停止")
        self._stop_btn.setMinimumHeight(40)
        self._stop_btn.setVisible(False)
        self._stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #8b3a3a;
                color: #e4e4ec;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover { background-color: #a04040; }
        """)
        self._stop_btn.clicked.connect(lambda: self.stop_requested.emit())
        btn_row.addWidget(self._stop_btn)

        layout.addLayout(btn_row)

        layout.addStretch()

    def _on_url_changed(self, text: str):
        """Auto-suggest workspace dir from repo name."""
        repo = text.rstrip("/").split("/")[-1].replace(".git", "")
        if repo and "/" in text:
            self._work_dir.setText(f"workspace/{repo}")

    def _on_start(self):
        self._start_btn.setVisible(False)
        self._stop_btn.setVisible(True)

        # Ensure workspace dir exists
        from pathlib import Path
        wd = self._work_dir.text().strip() or "workspace"
        Path(wd).mkdir(parents=True, exist_ok=True)

        self.start_requested.emit({
            "repo_url": self._url_input.text().strip(),
            "audience": self._audience.currentText(),
            "theme": self._theme.currentText(),
            "language": self._language.currentText(),
            "workspace_dir": wd,
        })

    def reset(self):
        self._start_btn.setVisible(True)
        self._stop_btn.setVisible(False)
