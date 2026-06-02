"""JobWorker — runs PipelineController in a QThread for GUI responsiveness."""

from PySide6.QtCore import QThread

from src.ui.signals import PipelineSignals
from src.controller import PipelineController
from src.pipeline.runner import PipelineCallbacks


class JobWorker(QThread):
    def __init__(self, controller: PipelineController, input_path: str,
                 workspace: str, stages=None, theme="gentleman", mode="run", parent=None):
        super().__init__(parent)
        self._ctrl = controller
        self._input = input_path
        self._workspace = workspace
        self._stages = stages
        self._theme = theme
        self._mode = mode
        self.signals = PipelineSignals()

    def run(self):
        cb = PipelineCallbacks(
            on_stage_start=lambda name: self.signals.stage_started.emit(name),
            on_stage_done=lambda name: self.signals.stage_done.emit(name),
            on_error=lambda stage, msg: self.signals.error_occurred.emit(stage, msg),
            on_log=lambda level, msg: self.signals.log_entry.emit(level, msg),
        )
        self._ctrl.run(
            input_path=self._input,
            workspace_dir=self._workspace,
            stages=self._stages,
            theme=self._theme,
            mode=self._mode,
            blocking=True,
            callbacks=cb,
        )
        job = self._ctrl.job_status()
        status = job.status if job else "unknown"
        self.signals.job_finished.emit(status)
