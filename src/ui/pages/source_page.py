"""Source stage page — original text preview with markdown rendering."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser,
    QPushButton, QGroupBox, QGridLayout,
)
from PySide6.QtCore import Qt, Signal
import markdown2


class SourcePage(QWidget):
    run_stage = Signal(str)

    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # left: metadata
        left = QWidget()
        left.setFixedWidth(220)
        left.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 12, 14, 12)
        ll.setSpacing(8)

        ll.addWidget(self._section("源文件信息"))
        self._meta = {}
        grp = QGroupBox()
        g = QGridLayout(grp)
        g.setSpacing(6)
        for row, (key, label) in enumerate([
            ("type", "类型"), ("chars", "字符数"),
            ("file", "文件名"), ("status", "状态"),
        ]):
            g.addWidget(QLabel(label + ":"), row, 0)
            val = QLabel("---")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setStyleSheet("color:#2C2416; font-size:12px;")
            g.addWidget(val, row, 1)
            self._meta[key] = val
        ll.addWidget(grp)
        ll.addStretch()
        layout.addWidget(left)

        # center: preview
        center = QWidget()
        center.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(8, 8, 8, 8)
        cl.setSpacing(0)
        self._preview = QTextBrowser()
        self._preview.setOpenExternalLinks(False)
        self._preview.setStyleSheet("border:none; background:#FFFFFF;")
        cl.addWidget(self._preview)
        layout.addWidget(center, stretch=1)

        # right: actions
        right = QWidget()
        right.setFixedWidth(220)
        right.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 12, 14, 12)
        rl.setSpacing(10)
        rl.addWidget(self._section("管线"))
        lbl = QLabel("content_audit\n内容审计 + 深度分析")
        lbl.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        rl.addWidget(lbl)
        btn = QPushButton("内容审计")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(lambda: self.run_stage.emit("content_audit"))
        rl.addWidget(btn)
        rl.addStretch()
        layout.addWidget(right)

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionTitle")
        return lbl

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        meta_path = ws / "source" / "source_meta.json"
        md_path = ws / "source" / "source.md"

        if meta_path.exists():
            import json
            meta = json.loads(meta_path.read_text("utf-8"))
            self._meta["type"].setText(meta.get("source_type", "---"))
            self._meta["file"].setText(meta.get("files", ["---"])[0])
            self._meta["status"].setText("已完成")
            self._meta["status"].setStyleSheet("color:#5A8A5A; font-size:12px; font-weight:600;")
        else:
            for w in self._meta.values():
                w.setText("---")

        if md_path.exists():
            text = md_path.read_text("utf-8")
            self._meta["chars"].setText(f"{len(text):,}")
            html = markdown2.markdown(text, extras=["fenced-code-blocks", "tables"])
            styled = (
                "<style>"
                "body{font-family:Segoe UI,sans-serif;font-size:14px;color:#2C2416;line-height:1.8;}"
                "h1,h2,h3{color:#B08D57;} code{background:#F5F2ED;padding:2px 6px;border-radius:3px;}"
                "pre{background:#F5F2ED;padding:12px;border-radius:6px;}"
                "</style>" + html
            )
            self._preview.setHtml(styled)
        else:
            self._preview.setPlainText("暂无源文件。请先打开文件并运行 normalize 阶段。")
