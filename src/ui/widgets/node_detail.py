"""Node detail + property panels. Matches UI mockup."""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget, QTextEdit,
    QPushButton, QTreeWidget, QTreeWidgetItem,
)
from PySide6.QtCore import Qt, Signal


class NodeDetail(QWidget):
    """Central panel: node title + 7 tabs + info pool tags."""

    TABS = ["narration", "hook", "foreshadow", "foreshadow2", "emotion", "shot", "audio"]
    TAB_LABELS = {
        "narration": "Narration", "hook": "Hook",
        "foreshadow": "Foreshadow", "foreshadow2": "Foreshadow 2",
        "emotion": "Emotion", "shot": "Shot Plan", "audio": "Audio",
    }

    def __init__(self):
        super().__init__()
        self.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header row
        hdr = QWidget()
        hdr.setStyleSheet("border:none; border-bottom:1px solid #E5E0D5;")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 10, 16, 10)
        self._title = QLabel("Select a node")
        self._title.setStyleSheet("font-weight:700; font-size:14px; border:none;")
        hl.addWidget(self._title)
        hl.addStretch()
        hl.addWidget(QPushButton("Edit Node"))
        layout.addWidget(hdr)

        # Tabs
        self._tabs = QTabWidget()
        self._tab_texts = {}
        for key in self.TABS:
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(16, 12, 16, 12)
            text = QTextEdit()
            text.setReadOnly(True)
            text.setStyleSheet("border:1px solid #E5E0D5; border-radius:4px; background:#FAF8F5;")
            wl.addWidget(text)
            self._tab_texts[key] = text
            self._tabs.addTab(w, self.TAB_LABELS[key])
        layout.addWidget(self._tabs)

        # Info pool
        pool_hdr = QLabel("  Info Pool")
        pool_hdr.setStyleSheet("font-weight:700; font-size:12px; padding:8px 0; border:none; border-top:1px solid #E5E0D5;")
        layout.addWidget(pool_hdr)
        self._pool = QWidget()
        self._pool.setStyleSheet("border:none;")
        self._pool_layout = QHBoxLayout(self._pool)
        self._pool_layout.setContentsMargins(16, 4, 16, 8)
        self._pool_layout.setSpacing(6)
        layout.addWidget(self._pool)

    def set_node(self, node: dict):
        self._title.setText(f"{node.get('id', '???')} | {node.get('purpose', '')[:60]}")
        for key in self.TABS:
            self._tab_texts[key].setPlainText(str(node.get(key, "") or ""))

    def set_info_pool(self, tags: list):
        while self._pool_layout.count():
            child = self._pool_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        for tag in tags:
            lbl = QLabel(tag)
            lbl.setStyleSheet(
                "background:#F0EDE8; color:#6B5D4A; border:1px solid #E5E0D5; "
                "border-radius:3px; padding:2px 8px; font-size:11px;")
            self._pool_layout.addWidget(lbl)
        self._pool_layout.addStretch()


class PropertyPanel(QWidget):
    """Right panel: key=value properties list."""

    def __init__(self):
        super().__init__()
        self.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        self.setMinimumWidth(260)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(10)
        hdr = QLabel("Node Properties")
        hdr.setStyleSheet("font-weight:700; font-size:14px; border:none;")
        layout.addWidget(hdr)
        self._props = QWidget()
        self._props.setStyleSheet("border:none;")
        self._props_layout = QVBoxLayout(self._props)
        self._props_layout.setContentsMargins(0, 0, 0, 0)
        self._props_layout.setSpacing(4)
        layout.addWidget(self._props)
        layout.addStretch()

    def set_properties(self, props: dict):
        while self._props_layout.count():
            child = self._props_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        for key, val in props.items():
            row = QWidget()
            row.setStyleSheet("border:none; border-bottom:1px dotted #E5E0D5;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 2, 0, 2)
            rl.setSpacing(8)
            kl = QLabel(str(key))
            kl.setStyleSheet("color:#8B7E6A; font-size:11px; border:none;")
            vl = QLabel(str(val))
            vl.setStyleSheet("color:#2C2416; font-size:12px; border:none;")
            vl.setWordWrap(True)
            rl.addWidget(kl)
            rl.addWidget(vl, stretch=1)
            self._props_layout.addWidget(row)
