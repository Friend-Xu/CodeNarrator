"""实时预览 — 嵌入式 QWebEngineView."""

from PySide6.QtCore import QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


PLACEHOLDER_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><style>
  body { background: #0d0d12; color: #8b8b9e; display: flex;
         align-items: center; justify-content: center; height: 100vh;
         margin: 0; font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }
  .msg { text-align: center; }
  .icon { font-size: 48px; margin-bottom: 16px; }
  h2 { color: #c4a35a; font-weight: 400; margin: 0; }
  p { color: #8b8b9e; font-size: 14px; }
</style></head>
<body>
  <div class="msg">
    <div class="icon">&#9654;</div>
    <h2>CodeNarrator</h2>
    <p>实时预览将在此显示</p>
  </div>
</body>
</html>"""


class LivePreview(QWidget):
    """右侧实时 HTML 预览."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("live_preview")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._label = QLabel("预览")
        self._label.setStyleSheet("QLabel { color: #8b8b9e; padding: 4px 12px; }")

        self._web = QWebEngineView()
        self._web.setMinimumWidth(300)

        layout.addWidget(self._label)
        layout.addWidget(self._web, 1)

        self.reset()

    def reset(self):
        self._web.setHtml(PLACEHOLDER_HTML, QUrl("file:///"))

    def show_html(self, html: str):
        self._web.setHtml(html, QUrl("file:///"))

    def show_file(self, path: str):
        self._web.setUrl(QUrl.fromLocalFile(path))
