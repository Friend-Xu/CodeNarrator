"""管线 pages 5-8: 章节, 音频, 渲染, 验证."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QTextBrowser, QPushButton,
)
from PySide6.QtCore import Qt, Signal, QTimer


class ChaptersPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "generate_audio"

    def __init__(self):
        super().__init__()
        self._chapters = {}
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        left = QWidget()
        left.setFixedWidth(220)
        left.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)
        ll.addWidget(self._section("章节"))
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setStyleSheet("border:none;")
        self._tree.currentItemChanged.connect(self._on_selected)
        ll.addWidget(self._tree)
        layout.addWidget(left)

        center = QWidget()
        center.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        self._preview = QTextBrowser()
        self._preview.setOpenExternalLinks(False)
        self._preview.setStyleSheet("border:none;")
        cl.addWidget(self._preview)
        layout.addWidget(center, stretch=1)

        right = QWidget()
        right.setFixedWidth(220)
        right.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)
        rl.addWidget(self._section("验收"))
        self._qa = QLabel("选择一个章节")
        self._qa.setWordWrap(True)
        self._qa.setStyleSheet("color:#6B5D4A; font-size:12px;")
        rl.addWidget(self._qa)
        rl.addStretch()
        rl.addWidget(self._section("管线"))
        rl.addWidget(QLabel("generate_audio\n文本-to-speech synthesis"))
        btn = QPushButton("Generate 音频")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(lambda: self.run_stage.emit(self.STAGE_NEXT))
        rl.addWidget(btn)
        layout.addWidget(right)

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionTitle")
        return lbl

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        chapters_dir = ws / "chapters"
        self._tree.clear()
        self._chapters = {}
        if not chapters_dir.exists():
            self._preview.setHtml("<p style='padding:40px;color:#8B7E6A;text-align:center;'>暂无章节。请先运行章节生成。</p>")
            return
        for ch_dir in sorted(chapters_dir.iterdir()):
            if not ch_dir.is_dir():
                continue
            html = ch_dir / "index.html"
            if not html.exists():
                continue
            name = ch_dir.name
            self._chapters[name] = str(html)
            self._tree.addTopLevelItem(QTreeWidgetItem([name]))
        if self._tree.topLevelItemCount() > 0:
            self._tree.setCurrentItem(self._tree.topLevelItem(0))

    def _on_selected(self, current, _prev):
        if not current:
            return
        ch_id = current.text(0)
        html_path = self._chapters.get(ch_id, "")
        if html_path:
            self._preview.setPlainText("加载中...")
            QTimer.singleShot(10, lambda p=html_path: self._load_preview(p))
            self._qa.setText("检查：CSS 变量、步骤导航、自动播放")

    def _load_preview(self, html_path):
        try:
            self._preview.setHtml(Path(html_path).read_text("utf-8"))
        except Exception:
            self._preview.setPlainText("无法加载章节预览")


class AudioPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "render_video"

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(QLabel("音频 — generate_audio stage"))
        self._info = QLabel("Run generate_audio to produce audio files.")
        self._info.setWordWrap(True)
        self._info.setStyleSheet("color:#6B5D4A; font-size:14px;")
        layout.addWidget(self._info)
        layout.addStretch()
        btn = QPushButton("渲染 Video")
        btn.setObjectName("primaryBtn")
        btn.setFixedWidth(160)
        btn.clicked.connect(lambda: self.run_stage.emit(self.STAGE_NEXT))
        layout.addWidget(btn)

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        ad = ws / "audio"
        if ad.exists():
            files = list(ad.glob("*.mp3"))
            self._info.setText(f"音频 files: {len(files)}\n\n" + "\n".join(f.name for f in sorted(files)[:20]))
        else:
            self._info.setText("No audio directory yet.")


class RenderPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "validate"

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(QLabel("渲染 — render_video stage"))
        self._info = QLabel("Video export output will appear here.")
        self._info.setWordWrap(True)
        self._info.setStyleSheet("color:#6B5D4A; font-size:14px;")
        layout.addWidget(self._info)
        layout.addStretch()
        btn = QPushButton("验证")
        btn.setObjectName("primaryBtn")
        btn.setFixedWidth(160)
        btn.clicked.connect(lambda: self.run_stage.emit(self.STAGE_NEXT))
        layout.addWidget(btn)

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        vp = ws / "renders" / "final" / "final.mp4"
        if vp.exists():
            mb = vp.stat().st_size / 1024 / 1024
            self._info.setText(f"Video 就绪: {mb:.1f} MB\n{vp}")
        else:
            self._info.setText("暂无视频. Run render_video first.")


class ValidatePage(QWidget):
    run_stage = Signal(str)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(QLabel("验证 — validation stage"))
        self._info = QLabel("Run validate to check chapter integrity.")
        self._info.setWordWrap(True)
        self._info.setStyleSheet("color:#6B5D4A; font-size:14px;")
        layout.addWidget(self._info)
        layout.addStretch()

    def load(self, workspace_dir: str):
        try:
            from src.modules.validation.reviewer import validate_scene_plan
            r = validate_scene_plan(workspace_dir)
            self._info.setText(
                f"风险: {r.get('risk_level','?')}\n"
                f"评分: {r.get('score',0)}\n"
                f"问题: {len(r.get('issues',[]))}")
        except Exception as e:
            self._info.setText(f"错误: {e}")
