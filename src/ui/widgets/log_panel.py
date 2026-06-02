from PySide6.QtWidgets import QPlainTextEdit


class LogPanel(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setObjectName("logView")
        self.setReadOnly(True)
        self.setMaximumBlockCount(2000)

    def append(self, text: str):
        self.appendPlainText(text)
        vb = self.verticalScrollBar()
        vb.setValue(vb.maximum())

    def append_external(self, level: str, message: str, stage: str = ""):
        prefix = {"stage": "->", "error": "x"}.get(level, " ")
        line = f"{prefix} [{stage}] {message}" if stage else f"{prefix} {message}"
        self.appendPlainText(line)
        vb = self.verticalScrollBar()
        vb.setValue(vb.maximum())
