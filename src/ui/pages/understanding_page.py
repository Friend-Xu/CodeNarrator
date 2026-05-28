"""分析页 — 展示 AI 分析结果."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QGroupBox,
)


class UnderstandingPage(QWidget):
    """Page 2: 项目分析 — 摘要、架构、技术栈."""

    analyze = Signal()
    proceed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("项目分析")
        title.setStyleSheet("QLabel { font-size: 20px; font-weight: bold; }")
        header.addWidget(title)
        header.addStretch()
        self._analyze_btn = QPushButton("重新分析")
        self._analyze_btn.clicked.connect(lambda: self.analyze.emit())
        header.addWidget(self._analyze_btn)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._content = QWidget()
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setSpacing(12)
        scroll.setWidget(self._content)
        layout.addWidget(scroll)

        self._proceed_btn = QPushButton("确认并继续 →")
        self._proceed_btn.setMinimumHeight(36)
        self._proceed_btn.clicked.connect(lambda: self.proceed.emit())
        layout.addWidget(self._proceed_btn)

    def show_loading(self):
        self._clear_content()
        self._content_layout.addWidget(QLabel("AI 正在分析仓库..."))
        self._analyze_btn.setEnabled(False)
        self._proceed_btn.setEnabled(False)

    def show_result(self, understanding):
        self._clear_content()
        self._analyze_btn.setEnabled(True)
        self._proceed_btn.setEnabled(True)

        self._add_section("项目名称", understanding.title)
        self._add_section("项目概述", understanding.summary)

        if understanding.problem and understanding.problem != "N/A":
            self._add_section("解决的问题", understanding.problem)
        if understanding.solution and understanding.solution != "N/A":
            self._add_section("解决方案", understanding.solution)

        if understanding.tech_stack:
            self._add_section("技术栈", ", ".join(understanding.tech_stack))

        if understanding.architecture:
            lines = []
            for a in understanding.architecture:
                lines.append(f"• {a.name}: {a.description}")
            self._add_section("架构", "\n".join(lines))

        if understanding.core_features:
            lines = []
            for f in understanding.core_features:
                lines.append(f"• {f.name}: {f.description}")
            self._add_section("核心功能", "\n".join(lines))

        if understanding.important_files:
            files_text = "\n".join(f"  {f}" for f in understanding.important_files[:15])
            self._add_section("关键文件", files_text)

    def _add_section(self, label: str, text: str):
        group = QGroupBox(label)
        group_layout = QVBoxLayout(group)
        content = QLabel(text)
        content.setWordWrap(True)
        content.setStyleSheet("QLabel { color: #e4e4ec; font-size: 13px; }")
        group_layout.addWidget(content)
        self._content_layout.addWidget(group)

    def _clear_content(self):
        while self._content_layout.count():
            item = self._content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
