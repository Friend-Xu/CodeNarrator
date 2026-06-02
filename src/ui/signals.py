"""Qt signals for thread-safe communication between PipelineController and GUI."""

from PySide6.QtCore import QObject, Signal


class PipelineSignals(QObject):
    stage_started = Signal(str)
    stage_done = Signal(str)
    error_occurred = Signal(str, str)
    log_entry = Signal(str, str)
    job_finished = Signal(str)
    status_changed = Signal()
