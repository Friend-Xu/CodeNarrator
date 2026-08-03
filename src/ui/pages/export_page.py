"""导出 page — 音频 + 渲染 + 验证 combined into one view."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QProgressBar,
)
from PySide6.QtCore import Qt, Signal


class ExportPage(QWidget):
    """⑥ 导出 — audio synthesis + video render + validation."""

    run_stage = Signal(str)

    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        left = QWidget()
        left.setFixedWidth(280)
        left.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(4)

        ll.addWidget(self._section("音频"))
        self._audio_list = QListWidget()
        self._audio_list.setMaximumHeight(150)
        self._audio_list.setStyleSheet("border:none; font-size:11px;")
        ll.addWidget(self._audio_list)

        self._audio_bar = QProgressBar()
        self._audio_bar.setMaximumHeight(4)
        self._audio_bar.setMaximum(1)
        self._audio_bar.setStyleSheet(
            "QProgressBar{background:#F0EDE8; border:none; border-radius:2px;}"
            "QProgressBar::chunk{background:#B08D57; border-radius:2px;}")
        ll.addWidget(self._audio_bar)

        ll.addSpacing(12)
        ll.addWidget(self._section("渲染"))
        self._render_info = QLabel("暂无视频")
        self._render_info.setWordWrap(True)
        self._render_info.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        ll.addWidget(self._render_info)

        ll.addSpacing(12)
        ll.addWidget(self._section("验证"))
        self._validate_info = QLabel("未验证")
        self._validate_info.setWordWrap(True)
        self._validate_info.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        ll.addWidget(self._validate_info)

        ll.addStretch()
        layout.addWidget(left)

        center = QWidget()
        center.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(8)

        cl.addWidget(self._section("音频详情"))
        self._audio_detail = QLabel("选择一个音频轨")
        self._audio_detail.setWordWrap(True)
        self._audio_detail.setStyleSheet("color:#2C2416; font-size:13px; padding:8px;")
        cl.addWidget(self._audio_detail)

        cl.addSpacing(8)
        cl.addWidget(self._section("渲染详情"))
        self._render_detail = QLabel("运行渲染生成最终视频文件")
        self._render_detail.setWordWrap(True)
        self._render_detail.setStyleSheet("color:#6B5D4A; font-size:13px; padding:8px;")
        cl.addWidget(self._render_detail)

        cl.addSpacing(8)
        cl.addWidget(self._section("验证结果"))
        self._validate_detail = QLabel("运行验证检查输出质量")
        self._validate_detail.setWordWrap(True)
        self._validate_detail.setStyleSheet("color:#6B5D4A; font-size:13px; padding:8px;")
        cl.addWidget(self._validate_detail)

        cl.addStretch()
        layout.addWidget(center, stretch=1)

        right = QWidget()
        right.setFixedWidth(200)
        right.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)

        rl.addWidget(self._section("操作"))
        self._run_audio_btn = QPushButton("生成音频")
        self._run_audio_btn.setObjectName("primaryBtn")
        self._run_audio_btn.clicked.connect(lambda: self.run_stage.emit("generate_audio"))
        rl.addWidget(self._run_audio_btn)
        self._run_render_btn = QPushButton("渲染视频")
        self._run_render_btn.clicked.connect(lambda: self.run_stage.emit("render_video"))
        rl.addWidget(self._run_render_btn)
        self._run_validate_btn = QPushButton("验证")
        self._run_validate_btn.clicked.connect(lambda: self.run_stage.emit("validate"))
        rl.addWidget(self._run_validate_btn)
        rl.addStretch()

        self._stats = QLabel("")
        self._stats.setWordWrap(True)
        self._stats.setStyleSheet("color:#8B7E6A; font-size:11px;")
        rl.addWidget(self._stats)
        layout.addWidget(right)

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionTitle")
        return lbl

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)

        # 音频
        ad = ws / "audio"
        self._audio_list.clear()
        files = []
        if ad.exists():
            files = sorted(ad.glob("*.mp3"))
            for af in files:
                kb = af.stat().st_size / 1024
                self._audio_list.addItem(QListWidgetItem(f"[=] {af.stem}  ({kb:.0f} KB)"))
        else:
            self._audio_list.addItem(QListWidgetItem("暂无音频"))

        total = max(self._audio_list.count() - (0 if ad.exists() else 0), 1)
        self._audio_bar.setMaximum(total)
        self._audio_bar.setValue(len(files))
        if files:
            self._audio_list.setCurrentRow(0)

        # 渲染
        vp = ws / "renders" / "final" / "final.mp4"
        if vp.exists():
            mb = vp.stat().st_size / 1024 / 1024
            self._render_info.setText(f"final.mp4 ({mb:.1f} MB)")
            self._render_detail.setText(f"Video 就绪: {vp}\nSize: {mb:.1f} MB")
        else:
            self._render_info.setText("暂无视频")
            self._render_detail.setText("运行渲染导出最终视频。")

        # 验证
        try:
            from src.modules.validation.reviewer import validate_scene_plan
            r = validate_scene_plan(workspace_dir)
            issues = r.get("issues", [])
            self._validate_info.setText(f"风险:{r.get('risk_level','?')} 评分:{r.get('score',0)} 问题:{len(issues)}")
            detail = "\n".join(f"- {iss}" for iss in issues[:15])
            self._validate_detail.setText(detail or "未发现问题")
        except Exception as e:
            self._validate_info.setText("错误")
            self._validate_detail.setText(str(e))

        self._stats.setText(
            f"音频: {len(files)} 轨\n"
            f"Video: {'就绪' if vp.exists() else '待处理'}\n"
            f"验证: {'完成' if '风险:' in self._validate_info.text() else '待处理'}"
        )
