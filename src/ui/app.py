"""Main Window — AI Presentation Studio with stage-based workflow UI."""

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Slot
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QSplitter, QWidget,
    QVBoxLayout, QHBoxLayout, QStackedWidget, QLabel, QPushButton,
)

from src.ui.widgets.checkpoint_sidebar import CheckpointSidebar
from src.ui.widgets.log_panel import LogPanel
from src.ui.widgets.live_preview import LivePreview
from src.ui.widgets.settings_dialog import SettingsDialog
from src.ui.pages.repo_page import RepoPage
from src.ui.pages.understanding_page import UnderstandingPage
from src.ui.pages.outline_page import OutlinePage
from src.ui.pages.scene_page import ScenePage
from src.ui.pages.render_page import RenderPage
from src.ui.workers.pipeline_worker import PipelineWorker

from src.config import load_config, save_config
from src.pipeline.runner import PipelineState
from src.ir.assembler import IRAssembler
from src.ir.exporter import export_ir
from src.adapters.html.renderer import render_html
from src.models.presentation import resolve_style


class MainWindow(QMainWindow):
    """AI Presentation Studio — stage-based workflow UI."""

    def __init__(self, light_qss: str = "", dark_qss: str = ""):
        super().__init__()
        self.setWindowTitle("CodeNarrator — AI 讲解工作台")
        self.resize(1400, 900)

        self._light_qss = light_qss
        self._dark_qss = dark_qss

        cfg = load_config()
        self._is_dark = cfg.get("ui_theme", "dark") == "dark"

        self._state: PipelineState | None = None
        self._assembler = IRAssembler()
        self._current_stage = "source"

        # Threaded worker
        self._worker = PipelineWorker()
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.finished.connect(self._worker.deleteLater)
        self._worker.log.connect(self._on_log)
        self._worker.stage_started.connect(self._on_stage_started)
        self._worker.stage_done.connect(self._on_stage_done)
        self._worker.stage_error.connect(self._on_stage_error)
        self._thread.start()

        # ── Layout ─────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        topbar = QHBoxLayout()
        topbar.setContentsMargins(12, 8, 12, 8)
        brand = QLabel("CodeNarrator")
        brand.setStyleSheet("QLabel { font-size: 16px; font-weight: bold; color: #c4a35a; }")
        topbar.addWidget(brand)
        topbar.addStretch()

        subtitle = QLabel("AI 讲解工作台")
        subtitle.setStyleSheet("QLabel { color: #8b8b9e; }")
        topbar.addWidget(subtitle)
        root.addLayout(topbar)

        # Divider
        div = QLabel()
        div.setFixedHeight(1)
        div.setStyleSheet("background-color: #2a2a38;")
        root.addWidget(div)

        # Horizontal: sidebar | workspace | preview
        hsplit = QSplitter(Qt.Orientation.Horizontal)
        hsplit.setHandleWidth(2)
        hsplit.setChildrenCollapsible(False)

        self._sidebar = CheckpointSidebar(dark_mode=self._is_dark)
        self._sidebar.stage_clicked.connect(self._navigate_to)
        self._sidebar.settings_clicked.connect(self._open_settings)
        self._sidebar.theme_toggled.connect(self._toggle_theme)
        hsplit.addWidget(self._sidebar)

        # Stacked pages
        self._stack = QStackedWidget()

        self._repo_page = RepoPage()
        self._repo_page.start_requested.connect(self._start_pipeline)
        self._repo_page.stop_requested.connect(self._stop_pipeline)
        self._stack.addWidget(self._repo_page)

        self._understand_page = UnderstandingPage()
        self._understand_page.analyze.connect(lambda: self._run_stage("understand"))
        self._understand_page.proceed.connect(lambda: self._navigate_to("plan"))
        self._stack.addWidget(self._understand_page)

        self._outline_page = OutlinePage()
        self._outline_page.regenerate.connect(lambda: self._run_stage("plan"))
        self._outline_page.proceed.connect(lambda: self._navigate_to("build"))
        self._outline_page.chapter_deleted.connect(self._on_chapter_deleted)
        self._stack.addWidget(self._outline_page)

        self._scene_page = ScenePage()
        self._scene_page.regenerate_all.connect(lambda: self._run_stage("build"))
        self._scene_page.scene_regen.connect(lambda sid: self._run_stage("build"))
        self._scene_page.scene_delete.connect(self._on_scene_deleted)
        self._scene_page.proceed.connect(self._assemble_and_preview)
        self._stack.addWidget(self._scene_page)

        self._render_page = RenderPage()
        self._render_page.render.connect(self._assemble_and_preview)
        self._stack.addWidget(self._render_page)

        hsplit.addWidget(self._stack)

        # Live preview
        self._preview = LivePreview()
        hsplit.addWidget(self._preview)

        hsplit.setSizes([200, 800, 400])
        hsplit.setStretchFactor(0, 0)
        hsplit.setStretchFactor(1, 1)
        hsplit.setStretchFactor(2, 1)
        # Vertical splitter: main area | log panel
        vsplit = QSplitter(Qt.Orientation.Vertical)
        vsplit.setHandleWidth(2)
        vsplit.setChildrenCollapsible(False)

        hsplit.setParent(None)
        vsplit.addWidget(hsplit)

        self._log = LogPanel()
        vsplit.addWidget(self._log)

        vsplit.setSizes([700, 140])
        vsplit.setStretchFactor(0, 1)
        vsplit.setStretchFactor(1, 0)

        root.addWidget(vsplit, 1)

        self._navigate_to("source")

    # ── Navigation ────────────────────────────────────────

    PAGE_INDEX = {
        "source": 0, "understand": 1, "plan": 2, "build": 3, "assemble": 4,
    }

    def _navigate_to(self, stage_id: str):
        self._current_stage = stage_id
        idx = self.PAGE_INDEX.get(stage_id, 0)
        self._stack.setCurrentIndex(idx)
        self._sidebar.set_active_stage(stage_id)

    # ── Pipeline ──────────────────────────────────────────

    def _start_pipeline(self, config: dict):
        repo_url = config["repo_url"]
        if not repo_url:
            self._on_log("错误: 未提供仓库地址")
            return
        self._state = PipelineState(
            repo_url=repo_url,
            audience=config["audience"],
            theme=config["theme"],
            language=config["language"],
            workspace_dir=config.get("workspace_dir", "workspace"),
        )
        self._on_log(f"开始处理: {repo_url}")
        self._running = True
        self._sidebar.mark_done("source")
        self._navigate_to("understand")
        self._understand_page.show_loading()
        self._run_stage("collect")

    def _run_stage(self, stage_name: str):
        if self._state is None:
            self._on_log("错误: 没有运行状态，请先在输入页配置项目")
            return
        if not getattr(self, '_running', True):
            return
        self._worker.request_stage.emit(self._state, stage_name)

    def _stop_pipeline(self):
        self._running = False
        self._worker.abort()
        self._repo_page.reset()
        self._on_log("用户停止运行")

    def _on_stage_started(self, stage_name: str):
        self._sidebar.set_active_stage(stage_name)

    def _on_stage_done(self, stage_name: str, result):
        self._sidebar.mark_done(stage_name)

        # Apply result to state (result arrives via signal, not shared memory)
        if stage_name == "collect" and result is not None:
            self._state.source_bundle = result
        elif stage_name == "understand" and result is not None:
            self._state.understanding = result
        elif stage_name == "plan" and result is not None:
            self._state.outline = result
        elif stage_name == "build" and result is not None:
            self._state.scenes = result

        if stage_name == "collect":
            self._run_stage("understand")
        elif stage_name == "understand":
            if self._state.understanding is None:
                self._on_log("分析结果为空，请检查 API 配置后重试")
                self._understand_page._analyze_btn.setEnabled(True)
                return
            self._understand_page.show_result(self._state.understanding)
            self._navigate_to("understand")
        elif stage_name == "plan":
            self._outline_page.show_outline(self._state.outline)
            self._navigate_to("plan")
        elif stage_name == "build":
            self._scene_page.show_scenes(self._state.scenes)
            self._navigate_to("build")
            self._refresh_preview()
        elif stage_name == "assemble":
            self._navigate_to("assemble")
            self._render_page.set_status("渲染完成", 100)
            self._refresh_preview()

    def _on_stage_error(self, stage_name: str, error_msg: str):
        self._on_log(f"[{stage_name}] 错误: {error_msg}")
        if stage_name == "collect":
            self._repo_page.reset()
        elif stage_name == "understand":
            self._understand_page._clear_content()
            label = QLabel()
            from PySide6.QtWidgets import QLabel
            error_label = QLabel(f"分析失败: {error_msg}")
            error_label.setWordWrap(True)
            error_label.setStyleSheet("QLabel { color: #e08080; font-size: 14px; }")
            hint = QLabel('请确认 API 配置正确后，点击"重新分析"重试')
            hint.setStyleSheet("QLabel { color: #8b8b9e; margin-top: 8px; }")
            self._understand_page._content_layout.addWidget(error_label)
            self._understand_page._content_layout.addWidget(hint)
            self._understand_page._analyze_btn.setEnabled(True)
            self._understand_page._proceed_btn.setEnabled(False)

    def _on_chapter_deleted(self, index: int):
        if self._state and self._state.outline:
            chapters = self._state.outline.chapters
            if 0 <= index < len(chapters):
                del chapters[index]
                self._outline_page.show_outline(self._state.outline)

    def _on_scene_deleted(self, scene_id: str):
        if self._state and self._state.scenes:
            self._state.scenes = [
                s for s in self._state.scenes if s.scene_id != scene_id
            ]
            self._scene_page.show_scenes(self._state.scenes)

    # ── Assembly + Preview ────────────────────────────────

    def _assemble_and_preview(self):
        if self._state is None:
            return
        self._navigate_to("assemble")
        self._render_page.set_status("正在组装...", 30)

        try:
            style = resolve_style(preset=self._state.theme)
            ir = self._assembler.assemble(
                source_url=self._state.repo_url,
                understanding=self._state.understanding,
                outline=self._state.outline,
                scenes=self._state.scenes,
                audience=self._state.audience,
                language=self._state.language,
                style=style,
            )
            self._render_page.set_status("正在导出...", 60)
            ir_path = export_ir(ir, output_dir=self._state.repo_output_dir)

            self._render_page.set_status("正在渲染 HTML...", 80)
            html_path = render_html(ir, output_dir=self._state.repo_output_dir)

            self._render_page.set_status("完成", 100)
            self._render_page.set_output_path(str(Path(html_path).resolve()))
            self._preview.show_file(str(Path(html_path).resolve()))
            self._sidebar.mark_done("assemble")
            self._on_log(f"导出完成: {html_path}")

        except Exception as e:
            self._render_page.set_status(f"错误: {e}", 0)
            self._on_log(f"组装错误: {e}")

    def _refresh_preview(self):
        if self._state is None or self._state.scenes is None:
            return
        try:
            style = resolve_style(preset=self._state.theme)
            ir = self._assembler.assemble(
                source_url=self._state.repo_url,
                understanding=self._state.understanding,
                outline=self._state.outline,
                scenes=self._state.scenes,
                audience=self._state.audience,
                language=self._state.language,
                style=style,
            )
            html = self._ir_to_html(ir)
            self._preview.show_html(html)
        except Exception:
            pass

    def _ir_to_html(self, ir) -> str:
        """Render IR to HTML string for live preview."""
        color = ir.style.color_scheme
        slides = ""
        for i, scene in enumerate(ir.scenes):
            evidence = ""
            for ref in scene.evidence_refs:
                evidence += f'<div class="evidence"><div class="evidence-label">{ref.file_path}</div>{ref.description}</div>\n'
            hook = f'<div class="hook">{scene.hook}</div>' if scene.hook else ""
            slides += f"""<div class="slide">
  <div class="slide-number">Scene {i + 1} / {len(ir.scenes)}</div>
  <div class="scene-header"><div class="slide-title">{scene.title}</div></div>
  {hook}
  <div class="narration">{scene.narration}</div>
  {evidence}
  <div class="duration">{scene.estimated_duration}s</div>
</div>\n"""

        return f"""<!DOCTYPE html>
<html lang="{ir.metadata.language}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{ir.metadata.title}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:{ir.style.font_family};background:{color.bg};color:{color.text};line-height:1.6}}
.slide{{min-height:100vh;padding:60px 80px;border-bottom:1px solid {color.border};display:flex;flex-direction:column;justify-content:center}}
.slide-number{{color:{color.accent};font-size:14px;font-weight:bold;margin-bottom:12px}}
.slide-title{{font-size:32px;font-weight:bold;margin-bottom:24px;color:{color.accent}}}
.narration{{font-size:18px;color:{color.text};max-width:900px;white-space:pre-wrap}}
.evidence{{margin-top:24px;padding:16px;background:{color.code_bg};border:1px solid {color.border};border-radius:{ir.style.border_radius};font-family:"Cascadia Code","JetBrains Mono",monospace;font-size:14px;white-space:pre-wrap;color:{color.code_text}}}
.evidence-label{{color:{color.accent_dim};font-size:12px;margin-bottom:8px}}
.duration{{color:{color.text_secondary};font-size:14px;margin-top:16px}}
.hook{{color:{color.accent_dim};font-size:16px;margin-bottom:16px;font-style:italic}}
.scene-header{{border-left:3px solid {color.accent};padding-left:16px;margin-bottom:24px}}
</style></head>
<body>
<div class="slide" style="text-align:center">
  <div class="slide-title">{ir.metadata.title}</div>
  <div class="narration">{ir.understanding.summary}</div>
  <div class="duration">{len(ir.outline.chapters)} chapters · {ir.outline.target_total_duration}s</div>
</div>
{slides}
</body></html>"""

    # ── Logging ────────────────────────────────────────────

    def _on_log(self, msg: str):
        self._log.append(msg)

    # ── Theme ────────────────────────────────────────────

    def _open_settings(self):
        dlg = SettingsDialog(self, current_theme="dark" if self._is_dark else "light")
        dlg.theme_changed.connect(self._apply_theme)
        dlg.exec()
        self._sidebar.update_theme_icon(self._is_dark)

    def _toggle_theme(self):
        self._is_dark = not self._is_dark
        self._apply_theme("dark" if self._is_dark else "light")

    def _apply_theme(self, theme: str):
        self._is_dark = (theme == "dark")
        qss = self._dark_qss if self._is_dark else self._light_qss
        QApplication.instance().setStyleSheet(qss)
        self._sidebar.update_theme_icon(self._is_dark)
        cfg = load_config()
        cfg["ui_theme"] = theme
        save_config(cfg)

    # ── Cleanup ────────────────────────────────────────────

    def closeEvent(self, event):
        self._worker.abort()
        self._thread.quit()
        self._thread.wait(3000)
        event.accept()
