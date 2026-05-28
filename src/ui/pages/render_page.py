"""渲染页 — 最终组装、预览和导出."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QLineEdit,
)


class RenderPage(QWidget):
    """Page 5: 渲染与导出 — 进度、输出路径、打开文件."""

    render = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("渲染与导出")
        title.setStyleSheet("QLabel { font-size: 20px; font-weight: bold; }")
        layout.addWidget(title)

        self._status = QLabel("就绪")
        self._status.setStyleSheet("QLabel { color: #8b8b9e; }")
        layout.addWidget(self._status)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        layout.addWidget(self._progress)

        path_row = QHBoxLayout()
        path_row.addWidget(QLabel("输出路径:"))
        self._output_path = QLineEdit()
        self._output_path.setReadOnly(True)
        path_row.addWidget(self._output_path, 1)
        layout.addLayout(path_row)

        btn_row = QHBoxLayout()
        self._render_btn = QPushButton("渲染")
        self._render_btn.setMinimumHeight(40)
        self._render_btn.clicked.connect(lambda: self.render.emit())
        btn_row.addWidget(self._render_btn)

        self._open_btn = QPushButton("在浏览器打开")
        self._open_btn.setEnabled(False)
        btn_row.addWidget(self._open_btn)
        layout.addLayout(btn_row)

        layout.addStretch()

    def set_status(self, text: str, progress: int = -1):
        self._status.setText(text)
        if progress >= 0:
            self._progress.setValue(progress)

    def set_output_path(self, path: str):
        self._output_path.setText(path)
        self._open_btn.setEnabled(bool(path))
        if path:
            import webbrowser
            self._open_btn.clicked.connect(lambda: webbrowser.open(path))
