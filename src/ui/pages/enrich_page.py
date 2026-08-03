"""Enrich stage page — per-step preview with review status and manual decisions."""

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QTextBrowser, QPushButton, QProgressBar, QDialog, QPlainTextEdit,
)
from PySide6.QtCore import Qt, Signal

# QWebEngineView（Chromium）渲染真实章节效果；不可用时回退 QTextBrowser
try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtCore import QUrl
    _HAS_WEBENGINE = True
except Exception:
    QWebEngineView = None
    QUrl = None
    _HAS_WEBENGINE = False

# 审查状态 → 列表前缀
_REVIEW_PREFIX = {
    "passed": "[✓]",
    "fixed": "[↻]",
    "flagged": "[!]",
}
_REVIEW_LABEL = {
    "passed": "已通过",
    "fixed": "已重生成",
    "flagged": "需处理",
}


class EnrichPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "generate_chapters"

    def __init__(self):
        super().__init__()
        self._steps_data = []
        self._enriched = {}
        self._workspace_dir = ""
        self._current_sid = ""
        self._preview_base = ""
        self._pending_idx = -1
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

        # center: real preview (web engine) or fallback
        center = QWidget()
        center.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(8, 8, 8, 8)
        cl.setSpacing(4)

        head = QHBoxLayout()
        title_lbl = QLabel("画面预览")
        title_lbl.setObjectName("sectionTitle")
        head.addWidget(title_lbl)
        head.addStretch()
        self._play_btn = QPushButton("播放本章")
        self._play_btn.clicked.connect(self._play_chapter)
        head.addWidget(self._play_btn)
        cl.addLayout(head)

        if _HAS_WEBENGINE:
            self._preview = QWebEngineView()
            self._preview.setStyleSheet("border:none; background:#FFFFFF;")
            self._preview.loadFinished.connect(self._on_loaded)
        else:
            self._preview = QTextBrowser()
            self._preview.setOpenExternalLinks(False)
            self._preview.setStyleSheet("border:none; background:#FFFFFF;")
        cl.addWidget(self._preview, stretch=1)
        layout.addWidget(center, stretch=1)

        # right: review status + manual decisions
        right = QWidget()
        right.setFixedWidth(240)
        right.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)
        rl.addWidget(self._section("步骤信息"))
        self._step_info = QLabel("请选择一个步骤")
        self._step_info.setWordWrap(True)
        self._step_info.setStyleSheet("color:#6B5D4A; font-size:12px;")
        rl.addWidget(self._step_info)

        self._review_label = QLabel("")
        self._review_label.setWordWrap(True)
        self._review_label.setStyleSheet("color:#6B5D4A; font-size:12px; padding:6px;"
                                         "background:#FAF8F5; border:1px solid #E5E0D5; border-radius:4px;")
        rl.addWidget(self._review_label)

        self._regen_btn = QPushButton("重新生成该步")
        self._regen_btn.clicked.connect(self._regen_step)
        self._edit_btn = QPushButton("编辑该步")
        self._edit_btn.clicked.connect(self._edit_step)
        self._pass_btn = QPushButton("标记为通过")
        self._pass_btn.clicked.connect(self._mark_passed)
        rl.addWidget(self._regen_btn)
        rl.addWidget(self._edit_btn)
        rl.addWidget(self._pass_btn)

        rl.addStretch()
        rl.addWidget(self._section("管线"))
        nl = QLabel("generate_chapters\nCreate HTML pages per chapter")
        nl.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        rl.addWidget(nl)
        btn = QPushButton("生成章节")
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
        self._workspace_dir = workspace_dir
        sp_path = ws / "scenes" / "scene_plan.json"
        enr_path = ws / "scenes" / "enriched_scenes.json"

        self._steps_data = []
        self._enriched = {}

        import json
        if sp_path.exists():
            sp = json.loads(sp_path.read_text("utf-8"))
            for ch in sp.get("chapters", []):
                for s in ch.get("steps", []):
                    self._steps_data.append(s)

        if enr_path.exists():
            enr = json.loads(enr_path.read_text("utf-8"))
            for item in enr.get("steps", []):
                self._enriched[item["step_id"]] = item

        if _HAS_WEBENGINE:
            from src.ui.preview_server import preview_url
            self._preview_base = preview_url(workspace_dir)

        self._reload_list()
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _reload_list(self):
        self._list.clear()
        try:
            self._list.currentRowChanged.disconnect(self._on_step_selected)
        except (RuntimeError, TypeError):
            pass
        for s in self._steps_data:
            sid = s.get("step_id", "?")
            enriched = self._enriched.get(sid)
            status = ""
            if enriched:
                status = enriched.get("review", {}).get("status", "")
            prefix = _REVIEW_PREFIX.get(status, "[=]" if not enriched else "[=]")
            item = QListWidgetItem(f"{prefix} {sid}  {s.get('title', '')[:45]}")
            item.setData(Qt.UserRole, sid)
            self._list.addItem(item)
        self._list.currentRowChanged.connect(self._on_step_selected)

        完成 = len(self._enriched)
        total = len(self._steps_data)
        self._progress.setMaximum(max(total, 1))
        self._progress.setValue(完成)
        self._progress_label.setText(f"{完成} / {total} 已富集")

    def _on_step_selected(self, row):
        if row < 0 or row >= len(self._steps_data):
            return
        s = self._steps_data[row]
        sid = s.get("step_id", "")
        self._current_sid = sid
        enriched = self._enriched.get(sid)

        if _HAS_WEBENGINE:
            self._show_web_preview(sid)
        else:
            html = enriched.get("html", "") if enriched else ""
            self._preview.setHtml(html or (
                "<div style='padding:40px;color:#8B7E6A;text-align:center;'>"
                f"<p>Step <b>{sid}</b> 尚未富集。</p>"
                f"<p>{s.get('title', '')[:120]}</p></div>"))

        self._step_info.setText(
            f"编号: {sid}\n"
            f"类型: {s.get('type', 'text')}\n"
            f"状态: {'已富集' if enriched else '待处理'}"
        )

        # 审查状态 + reason
        rev = (enriched or {}).get("review", {}) if enriched else {}
        rstatus = rev.get("status", "")
        reason = rev.get("reason", "")
        if rstatus:
            label = _REVIEW_LABEL.get(rstatus, rstatus)
            color = {"passed": "#27ae60", "fixed": "#B08D57", "flagged": "#e74c3c"}.get(rstatus, "#8B7E6A")
            text = f"审查: <b style='color:{color}'>{label}</b>"
            if reason:
                text += f"<br><span style='color:#8B7E6A;font-size:11px;'>{reason[:200]}</span>"
            self._review_label.setText(text)
        else:
            self._review_label.setText("审查: 未运行（重新生成章节后生效）")

    # ── WebEngine 预览 ───────────────────────────────────────────

    def _step_url(self, sid):
        """返回 (章节 index.html URL, 章节内 steps 索引)。索引 +1 因章节含标题卡。"""
        if not self._preview_base:
            return "", -1
        import json
        sp = Path(self._workspace_dir) / "scenes" / "scene_plan.json"
        if not sp.exists():
            return "", -1
        plan = json.loads(sp.read_text("utf-8"))
        for ch in plan.get("chapters", []):
            for i, st in enumerate(ch.get("steps", [])):
                if st.get("step_id") == sid:
                    url = f"{self._preview_base}/chapters/{ch['chapter_id']}/index.html"
                    return url, i + 1
        return "", -1

    def _show_web_preview(self, sid):
        url, idx = self._step_url(sid)
        if not url:
            self._preview.setHtml(
                "<div style='padding:40px;color:#8B7E6A;text-align:center;'>"
                f"<p>{sid}</p><p>请先生成章节。</p></div>")
            return
        if self._preview.url().toString() != url:
            self._pending_idx = idx
            self._preview.load(QUrl(url))
        else:
            self._jump(idx)

    def _on_loaded(self, ok):
        if ok and self._pending_idx >= 0:
            self._jump(self._pending_idx)
            self._pending_idx = -1

    def _jump(self, idx):
        self._preview.page().runJavaScript(
            f"if(window.renderStep) renderStep({idx});")

    def _play_chapter(self):
        if not self._current_sid:
            return
        url, _idx = self._step_url(self._current_sid)
        if url:
            self._preview.load(QUrl(url + "?autoplay=1"))

    def _regen_step(self):
        if not self._current_sid or not self._workspace_dir:
            return
        ws = Path(self._workspace_dir)
        sp = ws / "scenes" / "scene_plan.json"
        if not sp.exists():
            return
        self._regen_btn.setEnabled(False)
        try:
            from src.modules.content_enricher.enricher import regenerate_step
            new_step = regenerate_step(
                str(sp), str(ws), self._current_sid, reason="GUI 手动重新生成")
            if new_step:
                self._enriched[self._current_sid] = new_step
                self._reload_list()
                self._on_step_selected(self._list.currentRow())
        finally:
            self._regen_btn.setEnabled(True)

    def _mark_passed(self):
        if not self._current_sid or not self._workspace_dir:
            return
        from src.modules.content_enricher.enricher import mark_step_passed
        mark_step_passed(self._workspace_dir, self._current_sid)
        if self._current_sid in self._enriched:
            self._enriched[self._current_sid]["review"] = {
                "status": "passed", "reason": "用户人工确认"}
        self._reload_list()
        self._on_step_selected(self._list.currentRow())

    def _edit_step(self):
        if not self._current_sid or not self._workspace_dir:
            return
        enriched = self._enriched.get(self._current_sid)
        if not enriched:
            return
        dlg = _StepEditorDialog(self, self._current_sid, enriched)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.saved_step:
            self._enriched[self._current_sid] = dlg.saved_step
            self._reload_list()
            self._on_step_selected(self._list.currentRow())


class _StepEditorDialog(QDialog):
    """单步设备声明编辑器：JSON 编辑 + pydantic 校验 + 重渲染写回。"""

    def __init__(self, parent, step_id, enriched):
        super().__init__(parent)
        self.setWindowTitle(f"编辑步骤 {step_id}")
        self.resize(560, 420)
        self.saved_step = None
        self._step_id = step_id
        self._title = enriched.get("title", "")
        self._workspace_dir = parent._workspace_dir

        layout = QVBoxLayout(self)
        hint = QLabel("编辑 device + data JSON。保存后立即重新渲染并写回 enriched_scenes.json。")
        hint.setStyleSheet("color:#8B7E6A; font-size:11px;")
        layout.addWidget(hint)

        self._editor = QPlainTextEdit()
        payload = {"device": enriched.get("device", ""),
                   "data": enriched.get("data", {})}
        self._editor.setPlainText(
            json.dumps(payload, ensure_ascii=False, indent=2))
        self._editor.setStyleSheet(
            "font-family:Consolas,monospace; font-size:12px;")
        layout.addWidget(self._editor, stretch=1)

        self._err = QLabel("")
        self._err.setWordWrap(True)
        self._err.setStyleSheet("color:#e74c3c; font-size:11px;")
        layout.addWidget(self._err)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("保存")
        save.setObjectName("primaryBtn")
        save.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _save(self):
        try:
            obj = json.loads(self._editor.toPlainText())
        except Exception as e:
            self._err.setText(f"JSON 解析失败: {e}")
            return
        device = obj.get("device", "")
        data = obj.get("data", {})
        if not isinstance(data, dict):
            self._err.setText("data 必须是 JSON 对象")
            return
        from src.models.visual_device import DEVICE_REGISTRY
        model_cls = DEVICE_REGISTRY.get(device)
        if model_cls is None:
            self._err.setText(f"未知设备类型: {device}")
            return
        try:
            model_cls(**data)
        except Exception as e:
            self._err.setText(f"字段校验失败: {e}")
            return
        from src.modules.content_enricher.enricher import update_step_declaration
        step = update_step_declaration(
            self._workspace_dir, self._step_id, device, data, self._title)
        if step is None:
            self._err.setText("enriched_scenes.json 不存在，请先运行内容富集。")
            return
        self.saved_step = step
        self.accept()
