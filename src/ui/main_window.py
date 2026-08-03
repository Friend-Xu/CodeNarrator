"""Main window — mockup layout: sidebar | topbar + stepper + 3-column body + footer."""

from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFileDialog, QMessageBox,
    QComboBox,
)
from PySide6.QtCore import Qt

from src.controller import PipelineController
from src.ui.widgets.stage_nav import StageNav
from src.ui.widgets.pipeline_stepper import PipelineStepper
from src.ui.widgets.footer_bar import FooterBar
from src.ui.pages.source_page import SourcePage
from src.ui.pages.planning_page import PlanningPage
from src.ui.pages.storyboard_page import StoryboardPage
from src.ui.pages.enrich_page import EnrichPage
from src.ui.pages.export_page import ExportPage
from src.ui.pages.rest_pages import ChaptersPage
from src.ui.pages.dashboard import DashboardPage
from src.ui.worker import JobWorker


class MainWindow(QMainWindow):
    # 页面 → 可运行阶段映射（footer "运行当前/下一步" 使用）
    PAGE_STAGES = {
        "source": ["normalize", "content_audit"],
        "planning": ["plan_axes"],
        "storyboard": ["compile_storyboard"],
        "enrich": ["enrich_content"],
        "chapters": ["generate_chapters"],
        "export": ["generate_audio", "render_video", "validate"],
    }

    def __init__(self, controller: PipelineController):
        super().__init__()
        self._ctrl = controller
        self._worker = None
        self._input_path = ""
        self._last_log_id = 0
        self._current_page = "dashboard"

        self.setWindowTitle("CodeNarrator Workbench")
        self.resize(1600, 1000)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self._nav = StageNav()
        self._nav.page_selected.connect(self._on_page_selected)
        self._nav.workspace_opened.connect(self._open_workspace)
        self._nav.project_changed.connect(self._on_project_switched)
        root_layout.addWidget(self._nav)

        main_area = QWidget()
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self._build_topbar(main_layout)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 12, 12, 0)
        content_layout.setSpacing(10)

        self._stepper = PipelineStepper()
        self._stepper.stage_clicked.connect(self._on_stage_clicked)
        content_layout.addWidget(self._stepper)

        self._pages = QStackedWidget()
        self._source_page = SourcePage()
        self._source_page.run_stage.connect(self._run_stage)
        self._planning_page = PlanningPage()
        self._planning_page.run_stage.connect(self._run_stage)
        self._storyboard_page = StoryboardPage()
        self._storyboard_page.run_stage.connect(self._run_stage)
        self._enrich_page = EnrichPage()
        self._enrich_page.run_stage.connect(self._run_stage)
        self._chapters_page = ChaptersPage()
        self._chapters_page.run_stage.connect(self._run_stage)
        self._export_page = ExportPage()
        self._dashboard = DashboardPage(self._ctrl)

        pages = [
            (self._dashboard, "dashboard"),
            (self._source_page, "source"),
            (self._planning_page, "planning"),
            (self._storyboard_page, "storyboard"),
            (self._enrich_page, "enrich"),
            (self._chapters_page, "chapters"),
            (self._export_page, "export"),
        ]
        self._page_keys = {}
        for i, (widget, key) in enumerate(pages):
            self._pages.addWidget(widget)
            self._page_keys[key] = i

        # Map pipeline stage names to page keys
        self._stage_to_page = {
            "normalize": "source", "content_audit": "source",
            "plan_axes": "planning",
            "compile_storyboard": "storyboard", "enrich_content": "enrich",
            "generate_chapters": "chapters",
            "generate_audio": "export", "render_video": "export", "validate": "export",
        }

        content_layout.addWidget(self._pages, stretch=1)
        main_layout.addWidget(content, stretch=1)

        self._footer = FooterBar()
        self._footer.run_btn.clicked.connect(self._run_current_stage)
        self._footer.next_btn.clicked.connect(self._run_next_stage)
        self._footer.refresh_btn.clicked.connect(self._refresh)
        main_layout.addWidget(self._footer)

        root_layout.addWidget(main_area, stretch=1)
        self.setCentralWidget(root)

        self._refresh_timer = self.startTimer(2000)

    def _build_topbar(self, parent_layout):
        tb = QWidget()
        tb.setObjectName("topbar")
        tb.setFixedHeight(48)
        layout = QHBoxLayout(tb)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)

        self._project_label = QLabel("CodeNarrator 工作台")
        self._project_label.setStyleSheet("font-weight:600; font-size:14px; border:none;")

        self._stage_badge = QLabel("空闲")
        self._stage_badge.setObjectName("stageBadge")

        layout.addWidget(self._project_label)
        layout.addWidget(self._stage_badge)
        layout.addStretch()

        api_lbl = QLabel("Provider")
        api_lbl.setObjectName("apiLabel")
        layout.addWidget(api_lbl)

        from src.config import load_config, DEEPSEEK_MODEL, ANTHROPIC_MODEL
        self._provider_combo = QComboBox()
        self._provider_combo.addItem("DeepSeek", "deepseek")
        self._provider_combo.addItem("Anthropic", "anthropic")
        cfg = load_config()
        current = cfg.get("llm_provider", "deepseek")
        idx = self._provider_combo.findData(current)
        self._provider_combo.setCurrentIndex(max(idx, 0))
        self._provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        layout.addWidget(self._provider_combo)

        self._model_label = QLabel(
            DEEPSEEK_MODEL if current == "deepseek" else ANTHROPIC_MODEL)
        self._model_label.setObjectName("connectedBadge")
        layout.addWidget(self._model_label)

        open_btn = QPushButton("打开文件")
        open_btn.clicked.connect(self._open_file)
        self._run_btn = QPushButton("全部运行")
        self._run_btn.setObjectName("runBtn")
        self._run_btn.clicked.connect(self._run_pipeline)
        self._resume_btn = QPushButton("继续")
        self._resume_btn.setObjectName("resumeBtn")
        self._resume_btn.clicked.connect(self._resume_pipeline)
        self._stop_btn = QPushButton("停止")
        self._stop_btn.setObjectName("stopBtn")
        self._stop_btn.clicked.connect(self._ctrl.stop)
        self._stop_btn.setEnabled(False)

        layout.addWidget(open_btn)
        layout.addWidget(self._run_btn)
        layout.addWidget(self._resume_btn)
        layout.addWidget(self._stop_btn)
        parent_layout.addWidget(tb)

    def _on_provider_changed(self, idx):
        ptype = self._provider_combo.itemData(idx)
        if not ptype:
            return
        from src.config import load_config, save_config, DEEPSEEK_MODEL, ANTHROPIC_MODEL
        cfg = load_config()
        cfg["llm_provider"] = ptype
        save_config(cfg)
        self._model_label.setText(
            DEEPSEEK_MODEL if ptype == "deepseek" else ANTHROPIC_MODEL)

    def _open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开源文件", "",
            "Markdown (*.md);;Text (*.txt);;All Files (*)")
        if path:
            self._input_path = path
            name = path.replace("\\", "/").split("/")[-1]
            self._project_label.setText(name)
            ws_full = f"workspace/{Path(path).stem}"
            self._nav.set_project(name, ws_full)
            self._ctrl.workspace_dir = ws_full
            self._ctrl.load_workspace_state(ws_full)
            self._load_page("source")
            self._refresh()

    def _open_workspace(self):
        path = QFileDialog.getExistingDirectory(
            self, "打开工作目录", "workspace")
        if path:
            name = Path(path).name
            self._nav.set_project(name, path)
            self._ctrl.workspace_dir = path
            self._ctrl.load_workspace_state(path)
            self._project_label.setText(name)
            # Find source file: try parent dir for matching .md, then source/source.md
            parent_md = Path(path).parent / f"{name}.md"
            workspace_md = Path(path) / "source" / "source.md"
            if parent_md.exists():
                self._input_path = str(parent_md)
            elif workspace_md.exists():
                self._input_path = str(workspace_md)
            self._load_page("source")
            self._refresh()

    def _on_project_switched(self, workspace):
        if not workspace or workspace == self._ctrl.workspace_dir:
            return
        self._ctrl.workspace_dir = workspace
        self._ctrl.load_workspace_state(workspace)
        self._project_label.setText(Path(workspace).name)
        self._input_path = ""
        parent_md = Path(workspace).parent / f"{Path(workspace).name}.md"
        workspace_md = Path(workspace) / "source" / "source.md"
        if parent_md.exists():
            self._input_path = str(parent_md)
        elif workspace_md.exists():
            self._input_path = str(workspace_md)
        self._load_page("source")
        self._refresh()

    def _ws_paths(self):
        """Return (base_dir, full_workspace_path) for pipeline execution."""
        ws = self._ctrl.workspace_dir
        if not ws:
            return "workspace", ""
        wsp = Path(ws)
        return str(wsp.parent), str(wsp)

    def _run_pipeline(self):
        if not self._ctrl.workspace_dir:
            QMessageBox.warning(self, "请先打开文件", "请先打开文件或工作目录。")
            return
        if self._ctrl.status().is_busy:
            QMessageBox.warning(self, "正在运行", "请等待当前任务完成。")
            return
        if self._ctrl.status().completed_stages:
            ret = QMessageBox.question(
                self, "全部运行",
                "将重跑所有阶段（含已完成的），可能覆盖已有产物。是否继续？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ret != QMessageBox.StandardButton.Yes:
                return
        ws_dir, ws_full = self._ws_paths()
        self._ctrl.workspace_dir = ws_full
        self._run_btn.setEnabled(False)
        self._resume_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._footer.log.clear()
        self._last_log_id = 0
        self._worker = JobWorker(self._ctrl, self._input_path or ws_full, ws_dir, theme="gentleman")
        self._worker.signals.stage_started.connect(self._on_stage)
        self._worker.signals.stage_done.connect(self._on_stage_done)
        self._worker.signals.error_occurred.connect(self._on_error)
        self._worker.finished.connect(self._on_job_done)
        self._worker.start()

    def _resume_pipeline(self):
        if not self._ctrl.workspace_dir:
            QMessageBox.warning(self, "请先打开文件", "请先打开文件或工作目录。")
            return
        if self._ctrl.status().is_busy:
            QMessageBox.warning(self, "正在运行", "请等待当前任务完成。")
            return
        ws_dir, ws_full = self._ws_paths()
        self._ctrl.workspace_dir = ws_full
        self._run_btn.setEnabled(False)
        self._resume_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._footer.log.clear()
        self._last_log_id = 0
        self._worker = JobWorker(self._ctrl, self._input_path or ws_full, ws_dir, mode="resume", theme="gentleman")
        self._worker.signals.stage_started.connect(self._on_stage)
        self._worker.signals.stage_done.connect(self._on_stage_done)
        self._worker.signals.error_occurred.connect(self._on_error)
        self._worker.finished.connect(self._on_job_done)
        self._worker.start()

    def _refresh(self):
        self._dashboard.refresh()
        s = self._ctrl.status()
        self._stepper.set_state(s.stage, set(s.completed_stages))

    def _run_current_stage(self):
        """运行当前页面对应的第一个阶段（真实语义，非全量）。"""
        stages = self.PAGE_STAGES.get(self._current_page, [])
        if not stages:
            QMessageBox.information(self, "无阶段", "当前页面没有可运行的阶段。")
            return
        self._run_stage(stages[0])

    def _run_next_stage(self):
        """运行当前页面最后一个阶段的下一个阶段。"""
        stages = self.PAGE_STAGES.get(self._current_page, [])
        if not stages:
            return
        last = stages[-1]
        all_stages = PipelineController.ALL_STAGES
        if last in all_stages:
            idx = all_stages.index(last)
            if idx + 1 < len(all_stages):
                self._run_stage(all_stages[idx + 1])
                return
        QMessageBox.information(self, "无下一步", "当前已是最后一个阶段。")

    def _on_stage(self, name):
        self._stage_badge.setText(name)
        self._footer.log.append(f"-> {name}")

    def _on_stage_done(self, name):
        self._footer.log.append(f"  OK: {name}")
        self._refresh()

    def _on_error(self, stage, msg):
        self._footer.log.append(f"  x  [{stage}] {msg}")

    def _on_job_done(self):
        self._run_btn.setEnabled(True)
        self._resume_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self._stage_badge.setText("完成")
        self._refresh()

    def _on_page_selected(self, page_name):
        # page_name can be stage name (e.g. "normalize") or page key (e.g. "source")
        key = self._stage_to_page.get(page_name, page_name)
        self._current_page = key
        idx = self._page_keys.get(key, 0)
        self._pages.setCurrentIndex(idx)
        self._load_page(page_name)

    def _on_stage_clicked(self, stage_name):
        self._on_page_selected(stage_name)
        # Sync sidebar
        key = self._stage_to_page.get(stage_name, stage_name)
        for i in range(self._nav._list.count()):
            item = self._nav._list.item(i)
            if item.data(Qt.UserRole) == key:
                self._nav._list.setCurrentRow(i)
                break

    def _load_page(self, stage_name):
        ws = self._ctrl.workspace_dir or ""
        key = self._stage_to_page.get(stage_name, stage_name)
        if key == "dashboard":
            self._dashboard.refresh()
        elif key == "source":
            self._source_page.load(ws)
        elif key == "planning":
            self._planning_page.load(ws)
        elif key == "storyboard":
            self._storyboard_page.load(ws)
        elif key == "enrich":
            self._enrich_page.load(ws)
        elif key == "chapters":
            self._chapters_page.load(ws)
        elif key == "export":
            self._export_page.load(ws)

    def _run_stage(self, name):
        if not self._ctrl.workspace_dir:
            QMessageBox.warning(self, "请先打开文件", "请先打开文件或工作目录。")
            return
        if self._ctrl.status().is_busy:
            QMessageBox.warning(self, "正在运行", "请等待当前任务完成。")
            return
        ws_dir, ws_full = self._ws_paths()
        self._ctrl.workspace_dir = ws_full
        self._ctrl.run(self._input_path or ws_full, workspace_dir=ws_dir, stages=[name], theme="gentleman")

    def timerEvent(self, event):
        for e in self._ctrl.logs(tail=200):
            if e.id > self._last_log_id:
                self._footer.log.append_external(e.level, e.message, e.stage)
                self._last_log_id = e.id
        s = self._ctrl.status()
        self._stepper.set_state(s.stage, set(s.completed_stages))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F5:
            self._refresh()
            event.accept()
            return
        if (event.key() == Qt.Key.Key_Return
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self._run_current_stage()
            event.accept()
            return
        super().keyPressEvent(event)
