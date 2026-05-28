"""Warm Dark Studio + Soft Light themes."""

DARK_QSS = """
/* ── Base ─────────────────────────────────── */
QMainWindow {
    background-color: #131318;
    color: #e4e4ec;
}
QWidget {
    background-color: #131318;
    color: #e4e4ec;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
}

/* ── Menu bar ─────────────────────────────── */
QMenuBar {
    background-color: #0d0d12;
    color: #8b8b9e;
    border-bottom: 1px solid #2a2a38;
    padding: 2px 0;
}
QMenuBar::item:selected {
    background-color: #1a1a22;
    color: #e4e4ec;
}
QMenu {
    background-color: #1a1a22;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
}
QMenu::item:selected {
    background-color: #22222c;
}

/* ── Push buttons ─────────────────────────── */
QPushButton {
    background-color: #1a1a22;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    padding: 6px 16px;
    min-height: 28px;
}
QPushButton:hover {
    background-color: #22222c;
    border-color: #c4a35a;
}
QPushButton:pressed {
    background-color: #2a2a38;
}
QPushButton:disabled {
    background-color: #131318;
    color: #4a4a5e;
    border-color: #1a1a22;
}

/* Accent buttons */
QPushButton[cssClass="accent"] {
    background-color: #c4a35a;
    color: #0d0d12;
    border: none;
    font-weight: bold;
}
QPushButton[cssClass="accent"]:hover {
    background-color: #d4b36a;
}
QPushButton[cssClass="accent"]:pressed {
    background-color: #b4934a;
}

/* ── Labels ────────────────────────────────── */
QLabel {
    background: transparent;
    color: #e4e4ec;
    border: none;
}
QLabel[cssClass="secondary"] {
    color: #8b8b9e;
}
QLabel[cssClass="heading"] {
    font-size: 16px;
    font-weight: bold;
    color: #e4e4ec;
}

/* ── Line edits ────────────────────────────── */
QLineEdit {
    background-color: #0d0d12;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    padding: 8px 12px;
    selection-background-color: #c4a35a;
    selection-color: #0d0d12;
    font-size: 14px;
}
QLineEdit:focus {
    border-color: #c4a35a;
}

/* ── Combo boxes ───────────────────────────── */
QComboBox {
    background-color: #0d0d12;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    padding: 6px 12px;
}
QComboBox:hover { border-color: #c4a35a; }
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView {
    background-color: #1a1a22;
    border: 1px solid #2a2a38;
    selection-background-color: #22222c;
    color: #e4e4ec;
}

/* ── Tree views (file list) ────────────────── */
QTreeView, QTreeWidget {
    background-color: #0d0d12;
    alternate-background-color: #131318;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    outline: none;
}
QTreeView::item, QTreeWidget::item {
    padding: 4px 0;
    color: #e4e4ec;
}
QTreeView::item:selected, QTreeWidget::item:selected {
    background-color: #22222c;
    color: #c4a35a;
}
QTreeView::item:hover, QTreeWidget::item:hover {
    background-color: #1a1a22;
}

/* ── List views ────────────────────────────── */
QListView, QListWidget {
    background-color: #0d0d12;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    outline: none;
    padding: 4px;
}
QListView::item, QListWidget::item {
    padding: 6px 8px;
    color: #e4e4ec;
}
QListView::item:selected, QListWidget::item:selected {
    background-color: #22222c;
    color: #c4a35a;
}
QListView::item:hover, QListWidget::item:hover {
    background-color: #1a1a22;
}

/* ── Scroll areas ──────────────────────────── */
QScrollArea {
    border: none;
    background: transparent;
}

/* ── Scroll bars ───────────────────────────── */
QScrollBar:vertical {
    background-color: #131318;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background-color: #2a2a38;
    min-height: 30px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover { background-color: #3a3a4e; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background-color: #131318;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background-color: #2a2a38;
    min-width: 30px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover { background-color: #3a3a4e; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Splitter handles ──────────────────────── */
QSplitter::handle {
    background-color: #2a2a38;
}
QSplitter::handle:hover { background-color: #c4a35a; }
QSplitter::handle:horizontal { width: 2px; }
QSplitter::handle:vertical { height: 2px; }

/* ── Text edits ────────────────────────────── */
QTextEdit, QPlainTextEdit {
    background-color: #0a0a10;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
    border-radius: 6px;
    padding: 8px;
    selection-background-color: #c4a35a;
    selection-color: #0d0d12;
    font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
}
QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #c4a35a;
}

/* ── Progress bars ─────────────────────────── */
QProgressBar {
    border: 1px solid #2a2a38;
    border-radius: 4px;
    background-color: #0d0d12;
    text-align: center;
    color: #e4e4ec;
    font-size: 11px;
    height: 16px;
}
QProgressBar::chunk {
    background-color: #c4a35a;
    border-radius: 3px;
}

/* ── Tab widget ────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #2a2a38;
    background-color: #131318;
}
QTabBar::tab {
    background-color: #0d0d12;
    color: #8b8b9e;
    border: 1px solid #2a2a38;
    border-bottom: none;
    padding: 6px 16px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background-color: #131318;
    color: #c4a35a;
}
QTabBar::tab:hover:!selected {
    background-color: #1a1a22;
    color: #e4e4ec;
}

/* ── Group box ─────────────────────────────── */
QGroupBox {
    border: 1px solid #2a2a38;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
    color: #c4a35a;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}

/* ── Checkbox ──────────────────────────────── */
QCheckBox {
    color: #e4e4ec;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #2a2a38;
    border-radius: 3px;
    background-color: #0d0d12;
}
QCheckBox::indicator:checked {
    background-color: #c4a35a;
    border-color: #c4a35a;
}

/* ── Tool tips ─────────────────────────────── */
QToolTip {
    background-color: #22222c;
    color: #e4e4ec;
    border: 1px solid #2a2a38;
    padding: 4px 8px;
    border-radius: 4px;
    font-size: 12px;
}
"""

LIGHT_QSS = """
/* ── Base ─────────────────────────────────── */
QMainWindow {
    background-color: #faf8f5;
    color: #3a3a40;
}
QWidget {
    background-color: #faf8f5;
    color: #3a3a40;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
}

/* ── Menu bar ─────────────────────────────── */
QMenuBar {
    background-color: #f0ede8;
    color: #6b6b76;
    border-bottom: 1px solid #e0dcd6;
    padding: 2px 0;
}
QMenuBar::item:selected {
    background-color: #e8e4de;
    color: #3a3a40;
}
QMenu {
    background-color: #faf8f5;
    color: #3a3a40;
    border: 1px solid #e0dcd6;
}
QMenu::item:selected {
    background-color: #e8e4de;
}

/* ── Push buttons ─────────────────────────── */
QPushButton {
    background-color: #f0ede8;
    color: #3a3a40;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    padding: 6px 16px;
    min-height: 28px;
}
QPushButton:hover {
    background-color: #e8e4de;
    border-color: #a08050;
}
QPushButton:pressed {
    background-color: #d8d4ce;
}
QPushButton:disabled {
    background-color: #f5f2ef;
    color: #b0b0b8;
    border-color: #e8e4de;
}
QPushButton[cssClass="accent"] {
    background-color: #a08050;
    color: #ffffff;
    border: none;
    font-weight: bold;
}
QPushButton[cssClass="accent"]:hover {
    background-color: #b09060;
}
QPushButton[cssClass="accent"]:pressed {
    background-color: #907040;
}

/* ── Labels ────────────────────────────────── */
QLabel {
    background: transparent;
    color: #3a3a40;
    border: none;
}

/* ── Line edits ────────────────────────────── */
QLineEdit {
    background-color: #ffffff;
    color: #3a3a40;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    padding: 8px 12px;
    selection-background-color: #a08050;
    selection-color: #ffffff;
    font-size: 14px;
}
QLineEdit:focus {
    border-color: #a08050;
}

/* ── Combo boxes ───────────────────────────── */
QComboBox {
    background-color: #ffffff;
    color: #3a3a40;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    padding: 6px 12px;
}
QComboBox:hover { border-color: #a08050; }
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #d8d4ce;
    selection-background-color: #f0ede8;
    color: #3a3a40;
}

/* ── Tree views ────────────────────────────── */
QTreeView, QTreeWidget {
    background-color: #ffffff;
    alternate-background-color: #faf8f5;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    outline: none;
}
QTreeView::item, QTreeWidget::item {
    padding: 4px 0;
    color: #3a3a40;
}
QTreeView::item:selected, QTreeWidget::item:selected {
    background-color: #f0ede8;
    color: #a08050;
}
QTreeView::item:hover, QTreeWidget::item:hover {
    background-color: #f5f2ef;
}

/* ── List views ────────────────────────────── */
QListView, QListWidget {
    background-color: #ffffff;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    outline: none;
    padding: 4px;
}
QListView::item, QListWidget::item {
    padding: 6px 8px;
    color: #3a3a40;
}
QListView::item:selected, QListWidget::item:selected {
    background-color: #f0ede8;
    color: #a08050;
}
QListView::item:hover, QListWidget::item:hover {
    background-color: #f5f2ef;
}

/* ── Scroll areas ──────────────────────────── */
QScrollArea {
    border: none;
    background: transparent;
}

/* ── Scroll bars ───────────────────────────── */
QScrollBar:vertical {
    background-color: #f5f2ef;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background-color: #d0ccc6;
    min-height: 30px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover { background-color: #b8b4ae; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background-color: #f5f2ef;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background-color: #d0ccc6;
    min-width: 30px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover { background-color: #b8b4ae; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Splitter handles ──────────────────────── */
QSplitter::handle {
    background-color: #d8d4ce;
}
QSplitter::handle:hover { background-color: #a08050; }
QSplitter::handle:horizontal { width: 2px; }
QSplitter::handle:vertical { height: 2px; }

/* ── Text edits ────────────────────────────── */
QTextEdit, QPlainTextEdit {
    background-color: #faf8f5;
    color: #3a3a40;
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    padding: 8px;
    selection-background-color: #a08050;
    selection-color: #ffffff;
    font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
}
QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #a08050;
}

/* ── Progress bars ─────────────────────────── */
QProgressBar {
    border: 1px solid #d8d4ce;
    border-radius: 4px;
    background-color: #ffffff;
    text-align: center;
    color: #3a3a40;
    font-size: 11px;
    height: 16px;
}
QProgressBar::chunk {
    background-color: #a08050;
    border-radius: 3px;
}

/* ── Tab widget ────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #d8d4ce;
    background-color: #faf8f5;
}
QTabBar::tab {
    background-color: #f0ede8;
    color: #8b8b96;
    border: 1px solid #d8d4ce;
    border-bottom: none;
    padding: 6px 16px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background-color: #faf8f5;
    color: #a08050;
}
QTabBar::tab:hover:!selected {
    background-color: #e8e4de;
    color: #3a3a40;
}

/* ── Group box ─────────────────────────────── */
QGroupBox {
    border: 1px solid #d8d4ce;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
    color: #a08050;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}

/* ── Checkbox ──────────────────────────────── */
QCheckBox {
    color: #3a3a40;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #d8d4ce;
    border-radius: 3px;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #a08050;
    border-color: #a08050;
}

/* ── Tool tips ─────────────────────────────── */
QToolTip {
    background-color: #ffffff;
    color: #3a3a40;
    border: 1px solid #d8d4ce;
    padding: 4px 8px;
    border-radius: 4px;
    font-size: 12px;
}
"""
