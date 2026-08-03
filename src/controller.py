"""PipelineController — unified entry point for CLI, HTTP, and GUI.

Lives between the presentation layer (CLI/GUI) and execution layer (PipelineRunner).
All external callers must go through this controller — never call PipelineRunner directly.
"""

import uuid
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models.job import JobState, SystemStatus, LogEntry
from src.pipeline.runner import PipelineCallbacks, run_pipeline, PipelineState


class PipelineController:
    """Adapts PipelineRunner for async jobs + status query + event emission."""

    ALL_STAGES = [
        'normalize', 'content_audit', 'plan_axes', 'compile_storyboard', 'enrich_content',
        'generate_chapters', 'generate_audio', 'render_video', 'validate',
    ]

    def __init__(self):
        self._job: Optional[JobState] = None
        self._log: list[LogEntry] = []
        self._log_id = 0
        self._lock = threading.Lock()
        self._stop_flag = threading.Event()
        self._ui_page = "dashboard"
        self._selected_node = ""
        self._selected_chapter = ""
        self._selected_step = ""
        self._output_paths: dict[str, str] = {}
        self._project_id = ""
        self._workspace_dir = ""
        self._completed_stages: list[str] = []

    # ── status query ─────────────────────────────────────────────

    @property
    def workspace_dir(self) -> str:
        return self._workspace_dir

    @workspace_dir.setter
    def workspace_dir(self, value: str):
        self._workspace_dir = value or ""

    def load_workspace_state(self, workspace_dir: str):
        """Load completed_stages from workspace_state.json (if exists)."""
        import json
        sp = Path(workspace_dir) / "workspace_state.json"
        if sp.exists():
            try:
                data = json.loads(sp.read_text("utf-8"))
                # Map old stage names to new
                name_map = {
                    "plan_script": "plan_axes",
                    "build_scene": "compile_storyboard",
                }
                with self._lock:
                    for s in data.get("completed_stages", []):
                        mapped = name_map.get(s, s)
                        if mapped not in self._completed_stages:
                            self._completed_stages.append(mapped)
            except Exception:
                pass

    def status(self) -> SystemStatus:
        with self._lock:
            return SystemStatus(
                project_id=self._project_id,
                stage=self._job.stage if self._job and self._job.status == "running" else "init",
                is_busy=self._job is not None and self._job.status == "running",
                current_job=self._job.job_id if self._job else "",
                ui_page=self._ui_page,
                selected_node=self._selected_node,
                selected_chapter=self._selected_chapter,
                selected_step=self._selected_step,
                output_paths=dict(self._output_paths),
                completed_stages=list(self._completed_stages),
            )

    def job_status(self, job_id: str = "") -> Optional[JobState]:
        with self._lock:
            if self._job and (not job_id or self._job.job_id == job_id):
                return self._job.model_copy()
        return None

    def logs(self, tail: int = 50) -> list[LogEntry]:
        with self._lock:
            return self._log[-tail:]

    # ── selection ────────────────────────────────────────────────

    def select_node(self, node_id: str):
        with self._lock:
            self._selected_node = node_id
            self._selected_chapter = ""
            self._selected_step = ""
            if self._ui_page != "planning":
                self._ui_page = "planning"
        self._emit_log("info", f"Selected node: {node_id}")

    def select_chapter(self, chapter_id: str):
        with self._lock:
            self._selected_chapter = chapter_id
            self._selected_node = ""
            self._selected_step = ""
            self._ui_page = "chapters"
        self._emit_log("info", f"Selected chapter: {chapter_id}")

    def select_step(self, step_id: str):
        with self._lock:
            self._selected_step = step_id
            self._selected_node = ""
        self._emit_log("info", f"Selected step: {step_id}")

    # ── review / 单步干预（GUI 与 CLI 共用） ─────────────────────

    def review_status(self) -> list:
        """当前 workspace 的审查状态列表。"""
        from src.modules.content_enricher.enricher import load_review_status
        return load_review_status(self._workspace_dir)

    def regenerate_step(self, step_id: str, reason: str = "") -> Optional[dict]:
        """重新生成单个步骤的设备声明。"""
        from src.modules.content_enricher.enricher import regenerate_step
        ws = self._workspace_dir
        if not ws:
            return None
        sp = str(Path(ws) / "scenes" / "scene_plan.json")
        return regenerate_step(sp, ws, step_id, reason)

    def mark_step_passed(self, step_id: str) -> bool:
        from src.modules.content_enricher.enricher import mark_step_passed
        return mark_step_passed(self._workspace_dir, step_id)

    def update_step_declaration(self, step_id: str, device: str, data: dict,
                                title: str = "") -> Optional[dict]:
        """手动修改单步设备声明（校验失败抛 ValueError）。"""
        from src.modules.content_enricher.enricher import update_step_declaration
        return update_step_declaration(
            self._workspace_dir, step_id, device, data, title)

    # ── execution ────────────────────────────────────────────────

    def run(self, input_path: str, workspace_dir: str = "workspace",
            stages: Optional[list] = None, theme: str = "gentleman",
            mode: str = "run", blocking: bool = False,
            callbacks: object = None) -> str:
        """Launch pipeline asynchronously. Returns job_id immediately.

        Set blocking=True for synchronous execution (used by tests).
        callbacks: optional PipelineCallbacks for progress reporting.
        """
        stages = stages or self.ALL_STAGES
        job_id = uuid.uuid4().hex[:8]

        with self._lock:
            self._job = JobState(
                job_id=job_id, status="running", stage="",
                started_at=datetime.now().isoformat(),
            )
            self._project_id = Path(input_path).stem
            self._stop_flag.clear()

        if blocking:
            self._execute(input_path, workspace_dir, stages, theme, mode, job_id, callbacks)
        else:
            t = threading.Thread(
                target=self._execute,
                args=(input_path, workspace_dir, stages, theme, mode, job_id, callbacks),
                daemon=True,
            )
            t.start()
        return job_id

    def stop(self):
        self._stop_flag.set()
        with self._lock:
            if self._job:
                self._job.status = "stopped"
        self._emit_log("info", "Job stopped by user")

    # ── internal ─────────────────────────────────────────────────

    def _execute(self, input_path, workspace_dir, stages, theme, mode, job_id, user_cb=None):
        cb = PipelineCallbacks(
            on_stage_start=lambda name: (
                self._set_job_stage(name),
                self._emit_log("stage", f"Stage started: {name}"),
                (user_cb.on_stage_start(name) if user_cb else None),
            ),
            on_stage_done=lambda name: (
                self._emit_log("stage", f"Stage done: {name}"),
                self._complete_stage(name),
                (user_cb.on_stage_done(name) if user_cb else None),
            ),
            on_error=lambda stage, msg: (
                self._emit_log("error", f"[{stage}] {msg}"),
                (user_cb.on_error(stage, msg) if user_cb else None),
            ),
            on_log=lambda level, msg: (
                self._emit_log(level, msg),
                (user_cb.on_log(level, msg) if user_cb else None),
            ),
        )

        try:
            state = run_pipeline(input_path, workspace_dir, stages=stages,
                                 theme=theme, mode=mode, callbacks=cb)
            with self._lock:
                if self._job:
                    self._job.status = "done" if not state.has_errors() else "failed"
                    self._job.stage = ""
                    self._job.progress = 1.0
                if state.has_errors():
                    for e in state.errors:
                        self._emit_log("error", e)
                self._output_paths = {
                    "source_md": state.source_md_path,
                    "project_ir": state.project_ir_path,
                    "scene_plan": state.scene_plan_path,
                    "chapters": state.chapters_dir,
                    "video": state.output_video_path,
                }
                self._workspace_dir = state.workspace_dir
        except Exception as e:
            with self._lock:
                if self._job:
                    self._job.status = "failed"
                    self._job.error = str(e)
            self._emit_log("error", f"Pipeline crashed: {e}")

    def _set_job_stage(self, name: str):
        with self._lock:
            if self._job:
                self._job.stage = name

    def _complete_stage(self, name: str):
        with self._lock:
            if name not in self._completed_stages:
                self._completed_stages.append(name)

    def _emit_log(self, level: str, message: str):
        self._log_id += 1
        entry = LogEntry(
            id=self._log_id, level=level, message=message,
            timestamp=datetime.now().isoformat(),
        )
        with self._lock:
            self._log.append(entry)
