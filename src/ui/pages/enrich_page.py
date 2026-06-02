"""Enrich stage page — per-step HTML preview with status tracking."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QTextBrowser, QPushButton, QProgressBar,
)
from PySide6.QtCore import Qt, Signal


class EnrichPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "generate_chapters"

    def __init__(self):
        super().__init__()
        self._steps_data = []
        self._enriched = {}
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # left: step list + progress
        left = QWidget()
        left.setFixedWidth(260)
        left.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)
        ll.addWidget(self._section("步骤"))
        self._list = QListWidget()
        self._list.setStyleSheet("border:none; font-size:11px;")
        self._list.currentRowChanged.connect(self._on_step_selected)
        ll.addWidget(self._list)

        self._progress = QProgressBar()
        self._progress.setStyleSheet(
            "QProgressBar{background:#F0EDE8; border:none; border-radius:3px; height:6px;}"
            "QProgressBar::chunk{background:#B08D57; border-radius:3px;}")
        self._progress.setMaximum(1)
        ll.addWidget(self._progress)

        self._progress_label = QLabel("0 / 0")
        self._progress_label.setStyleSheet("color:#8B7E6A; font-size:11px;")
        ll.addWidget(self._progress_label)
        layout.addWidget(left)

        # center: HTML preview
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

        # right: info + next
        right = QWidget()
        right.setFixedWidth(220)
        right.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)
        rl.addWidget(self._section("步骤信息"))
        self._step_info = QLabel("请选择一个步骤")
        self._step_info.setWordWrap(True)
        self._step_info.setStyleSheet("color:#6B5D4A; font-size:12px;")
        rl.addWidget(self._step_info)
        rl.addStretch()
        rl.addWidget(self._section("管线"))
        nl = QLabel("generate_chapters\nCreate HTML pages per chapter")
        nl.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        rl.addWidget(nl)
        btn = QPushButton("Generate 章节")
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
        sp_path = ws / "scenes" / "scene_plan.json"
        enr_path = ws / "scenes" / "enriched_scenes.json"

        self._steps_data = []
        self._enriched = {}

        import json
        if sp_path.exists():
            sp = json.loads(sp_path.read_text("utf-8"))
            for ch in sp.get("chapters", []):
                for s in ch.get("步", []):
                    self._steps_data.append(s)

        if enr_path.exists():
            enr = json.loads(enr_path.read_text("utf-8"))
            for item in enr.get("步", []):
                self._enriched[item["step_id"]] = item.get("html", "")

        self._list.clear()
        self._list.currentRowChanged.disconnect(self._on_step_selected)
        for s in self._steps_data:
            sid = s.get("step_id", "?")
            status = "[=]" if sid in self._enriched else "[ ]"
            item = QListWidgetItem(f"{status} {sid}  {s.get('title', '')[:45]}")
            item.setData(Qt.UserRole, sid)
            self._list.addItem(item)
        self._list.currentRowChanged.connect(self._on_step_selected)

        完成 = len(self._enriched)
        total = len(self._steps_data)
        self._progress.setMaximum(max(total, 1))
        self._progress.setValue(完成)
        self._progress_label.setText(f"{完成} / {total} 已富集")
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _on_step_selected(self, row):
        if row < 0 or row >= len(self._steps_data):
            return
        s = self._steps_data[row]
        sid = s.get("step_id", "")
        html = self._enriched.get(sid, "")

        if html:
            self._preview.setHtml(html)
        else:
            self._preview.setHtml(
                "<div style='padding:40px;color:#8B7E6A;text-align:center;'>"
                f"<p>Step <b>{sid}</b> not yet 已富集.</p>"
                f"<p>{s.get('title', '')[:120]}</p>"
                "</div>")

        self._step_info.setText(
            f"编号: {sid}\n"
            f"类型: {s.get('type', 'text')}\n"
            f"状态: {'已富集' if html else '待处理'}"
        )
