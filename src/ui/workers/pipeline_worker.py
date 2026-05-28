"""Pipeline Worker — runs CodeNarrator stages in a QThread with detailed logging."""

import logging

from PySide6.QtCore import QObject, Signal, Slot

from src.pipeline.runner import PipelineRunner, PipelineState, Stage
from src.models.errors import PipelineError


class _LogBridge(logging.Handler):
    """Redirect Python logging to the worker's log signal."""

    def __init__(self, log_signal: Signal):
        super().__init__()
        self._signal = log_signal

    def emit(self, record: logging.LogRecord):
        try:
            msg = self.format(record)
            self._signal.emit(msg)
        except Exception:
            pass


class PipelineWorker(QObject):
    """Executes pipeline stages on a background thread via moveToThread."""

    request_stage = Signal(object, str)
    log = Signal(str)
    stage_started = Signal(str)
    stage_progress = Signal(str, int)
    stage_done = Signal(str, object)
    stage_error = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._runner = PipelineRunner()
        self._abort = False
        self.request_stage.connect(self._run_stage)

        # Bridge Python logging to UI log panel
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        bridge = _LogBridge(self.log)
        bridge.setFormatter(logging.Formatter("%(message)s"))
        root_logger.addHandler(bridge)

    @Slot(object, str)
    def _run_stage(self, state: PipelineState, stage_name: str):
        self._abort = False
        stage_info = {
            "collect": ("采集源码", "source_bundle"),
            "understand": ("AI 分析仓库", "understanding"),
            "plan": ("规划章节大纲", "outline"),
            "build": ("生成讲解场景", "scenes"),
            "assemble": ("组装渲染输出", None),
        }
        if stage_name not in stage_info:
            self.stage_error.emit(stage_name, f"未知阶段: {stage_name}")
            return

        label, result_attr = stage_info[stage_name]
        self.stage_started.emit(stage_name)

        if stage_name == "collect":
            wd = getattr(state, 'workspace_dir', 'workspace')
            repo = state.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
            clone_path = f"{wd}/{repo}"
            self.log.emit(f"⬇ 正在克隆: {state.repo_url}")
            self.log.emit(f"  → {clone_path}/")
        elif stage_name == "understand":
            n = len(state.source_bundle.files) if state.source_bundle else 0
            self.log.emit(f"🔍 [{label}] 分析 {n} 个文件 (AI 调用中...)")
        elif stage_name == "plan":
            title = state.understanding.title if state.understanding else "?"
            self.log.emit(f"📋 [{label}] 基于「{title}」规划章节 (AI 调用中...)")
        elif stage_name == "build":
            n = len(state.outline.chapters) if state.outline else 0
            self.log.emit(f"🎬 [{label}] 为 {n} 个章节生成场景 (AI 调用中...)")
        elif stage_name == "assemble":
            n = len(state.scenes) if state.scenes else 0
            self.log.emit(f"📦 [{label}] 组装 {n} 个场景 + 渲染 HTML")

        self.stage_progress.emit(stage_name, 10)

        try:
            if self._abort:
                return
            self._execute_stage(state, stage_name)
        except PipelineError as e:
            self._try_recover(state, stage_name)
        except Exception as e:
            self.stage_progress.emit(stage_name, 0)
            self.stage_error.emit(stage_name, str(e))
            self.log.emit(f"  ✗ {label} 失败: {e}")

    def _execute_stage(self, state: PipelineState, stage_name: str):
        method_map = {
            "collect": self._runner._stage_collect,
            "understand": self._runner._stage_understand,
            "plan": self._runner._stage_plan,
            "build": self._runner._stage_build,
            "assemble": self._runner._stage_assemble,
        }
        result_attr_map = {
            "collect": "source_bundle",
            "understand": "understanding",
            "plan": "outline",
            "build": "scenes",
            "assemble": None,
        }

        method = method_map[stage_name]
        result_attr = result_attr_map[stage_name]
        method(state)
        self.stage_progress.emit(stage_name, 100)

        if stage_name == "collect":
            n = len(state.source_bundle.files)
            wd = getattr(state, 'workspace_dir', 'workspace')
            repo = state.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
            self.log.emit(f"  ✓ 克隆完成 → {wd}/{repo}/ ({n} 个文件)")
        elif stage_name == "understand":
            title = state.understanding.title
            tech = ", ".join(state.understanding.tech_stack[:8]) if state.understanding.tech_stack else "?"
            arch_n = len(state.understanding.architecture)
            feat_n = len(state.understanding.core_features)
            self.log.emit(f"  ✓ 分析完成: {title}")
            self.log.emit(f"  → 技术栈: {tech}")
            self.log.emit(f"  → 架构组件: {arch_n} 个，核心功能: {feat_n} 个")
        elif stage_name == "plan":
            n = len(state.outline.chapters)
            dur = state.outline.target_total_duration
            self.log.emit(f"  ✓ 规划完成: {n} 章，共 {dur}s")
        elif stage_name == "build":
            n = len(state.scenes)
            dur = sum(s.estimated_duration for s in state.scenes)
            self.log.emit(f"  ✓ 场景生成完成: {n} 个场景，共 {dur}s")
        elif stage_name == "assemble":
            out = getattr(state, 'repo_output_dir', state.output_dir)
            self.log.emit(f"  ✓ 组装 + 渲染完成 → {out}/")

        result = getattr(state, result_attr) if result_attr else None
        self.stage_done.emit(stage_name, result)

    def _try_recover(self, state: PipelineState, stage_name: str):
        labels = {"understand": "AI 分析", "plan": "章节规划", "build": "场景生成"}
        label = labels.get(stage_name, stage_name)

        if stage_name == "understand":
            self.log.emit(f"  ⚠ {label} 失败，使用启发式分析降级...")
        elif stage_name == "plan":
            self.log.emit(f"  ⚠ {label} 失败，使用模板大纲降级...")
        elif stage_name == "build":
            self.log.emit(f"  ⚠ {label} 失败，使用降级场景...")
        else:
            self.stage_error.emit(stage_name, f"{stage_name} 阶段不可降级")
            return

        try:
            stage_enum = {
                "understand": Stage.UNDERSTAND,
                "plan": Stage.PLAN,
                "build": Stage.BUILD,
            }.get(stage_name)
            if stage_enum:
                self._runner._recover(state, stage_enum)
            self.stage_progress.emit(stage_name, 100)
            if stage_name == "understand":
                self.log.emit(f"  ✓ 启发式分析完成")
                self.stage_done.emit(stage_name, state.understanding)
            elif stage_name == "plan":
                self.log.emit(f"  ✓ 模板大纲完成")
                self.stage_done.emit(stage_name, state.outline)
            elif stage_name == "build":
                self.log.emit(f"  ✓ 降级场景完成")
                self.stage_done.emit(stage_name, state.scenes)
        except Exception as e:
            self.stage_error.emit(stage_name, str(e))
            self.log.emit(f"  ✗ 降级也失败: {e}")

    def abort(self):
        self._abort = True
