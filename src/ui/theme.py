"""Warm light theme for CodeNarrator GUI."""

QSS = """
QMainWindow {
    background-color: #F0EDE8;
    color: #2C2416;
}
QWidget {
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}
QWidget#sidebar {
    background-color: #F5F2ED;
    border-right: 1px solid #E5E0D5;
}
QWidget#sidebar QLabel#logoText {
    font-size: 16px;
    font-weight: 700;
    color: #2C2416;
}
QWidget#sidebar QLabel#projectLabel {
    color: #8B7E6A;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QWidget#sidebar QComboBox {
    background-color: #FFFFFF;
    color: #2C2416;
    border: 1px solid #D5CFC5;
    border-radius: 4px;
    padding: 4px 8px;
}
QWidget#sidebar QPushButton {
    background-color: #FFFFFF;
    color: #2C2416;
    border: 1px solid #D5CFC5;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}
QWidget#sidebar QPushButton:hover { border-color: #B08D57; }
QListWidget#navList {
    background: transparent;
    border: none;
    outline: none;
    font-size: 13px;
}
QListWidget#navList::item {
    color: #6B5D4A;
    padding: 8px 12px;
    border-radius: 6px;
    margin: 1px 4px;
}
QListWidget#navList::item:hover {
    background-color: #EBE6DD;
    color: #2C2416;
}
QListWidget#navList::item:selected {
    background-color: #E8DFD0;
    color: #B08D57;
    font-weight: 600;
}
QWidget#topbar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E5E0D5;
}
QLabel#stageText {
    color: #8B7E6A;
    font-size: 12px;
    font-weight: 500;
}
QLabel#apiLabel {
    color: #8B7E6A;
    font-size: 11px;
    background: #F5F2ED;
    border: 1px solid #E5E0D5;
    border-radius: 3px;
    padding: 2px 8px;
}
QLabel#connectedBadge {
    color: #5A8A5A;
    font-size: 11px;
    font-weight: 600;
}
QSplitter::handle {
    background-color: #E5E0D5;
    width: 1px;
    height: 1px;
}
QTreeWidget, QListWidget, QTableWidget {
    background-color: #FFFFFF;
    color: #2C2416;
    border: 1px solid #E5E0D5;
    border-radius: 4px;
    alternate-background-color: #FAF8F5;
}
QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #F0E8D8;
    color: #2C2416;
}
QTreeWidget::item:hover, QListWidget::item:hover { background-color: #F5F0EA; }
QHeaderView::section {
    background-color: #F8F5F0;
    color: #8B7E6A;
    border: none;
    border-bottom: 1px solid #E5E0D5;
    padding: 4px 8px;
    font-weight: 600;
    font-size: 12px;
}
QPushButton {
    background-color: #FFFFFF;
    color: #2C2416;
    border: 1px solid #D5CFC5;
    border-radius: 4px;
    padding: 6px 14px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #F5F0EA;
    border-color: #B08D57;
}
QPushButton#runBtn {
    background-color: #B08D57;
    border-color: #9A7A4A;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#runBtn:hover { background-color: #9A7A4A; }
QPushButton#stopBtn {
    background-color: #C44E4E;
    border-color: #A83D3D;
    color: #FFFFFF;
}
QPushButton#primaryBtn {
    background-color: #B08D57;
    border-color: #9A7A4A;
    color: #FFFFFF;
    font-weight: 600;
    border-radius: 4px;
    padding: 8px 16px;
}
QPushButton#primaryBtn:hover { background-color: #9A7A4A; }
QLabel#sectionTitle {
    font-size: 14px;
    font-weight: 700;
    color: #2C2416;
    padding: 4px 0;
    border-bottom: 1px solid #E5E0D5;
}
QLabel#stageBadge {
    background-color: #F0E8D8;
    color: #8B6D3B;
    padding: 2px 10px;
    border-radius: 3px;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid #E5D8C0;
}
QTabWidget::pane {
    background-color: #FFFFFF;
    border: 1px solid #E5E0D5;
    border-top: none;
}
QTabBar::tab {
    background-color: #F5F0EA;
    color: #8B7E6A;
    border: 1px solid #E5E0D5;
    padding: 6px 16px;
    margin-right: 1px;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #2C2416;
    border-bottom: 2px solid #B08D57;
    font-weight: 600;
}
QTextEdit, QPlainTextEdit, QTextBrowser {
    background-color: #FFFFFF;
    color: #2C2416;
    border: 1px solid #E5E0D5;
    border-radius: 4px;
    selection-background-color: #F0E8D8;
}
QPlainTextEdit#logView {
    background-color: #F5F2ED;
    color: #6B5D4A;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 11px;
    border: 1px solid #E5E0D5;
    border-radius: 6px;
}
QGroupBox {
    font-weight: 600;
    color: #2C2416;
    border: 1px solid #E5E0D5;
    border-radius: 6px;
    margin-top: 8px;
    padding-top: 16px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
}
QScrollBar:vertical { background: transparent; width: 6px; }
QScrollBar::handle:vertical {
    background: #D5CFC5;
    border-radius: 3px;
    min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 6px; }
QScrollBar::handle:horizontal {
    background: #D5CFC5;
    border-radius: 3px;
    min-width: 20px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
"""
