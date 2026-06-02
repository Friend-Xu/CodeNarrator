"""Workbench page — 3-column: chapter tree | node detail | properties."""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QLineEdit,
)
from PySide6.QtCore import Qt, Signal

from src.controller import PipelineController
from src.ui.widgets.node_detail import NodeDetail, PropertyPanel


class WorkbenchPage(QWidget):
    node_selected = Signal(str)

    def __init__(self, controller: PipelineController):
        super().__init__()
        self._ctrl = controller
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Left: chapter tree
        left = QWidget()
        left.setFixedWidth(280)
        left.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        tree_hdr = QLabel("  Chapters")
        tree_hdr.setFixedHeight(36)
        tree_hdr.setStyleSheet("font-weight:700; font-size:13px; border:none; border-bottom:1px solid #E5E0D5;")
        ll.addWidget(tree_hdr)
        search = QLineEdit()
        search.setPlaceholderText("Search...")
        search.setStyleSheet("margin:6px; padding:4px 8px; border:1px solid #E5E0D5; border-radius:4px;")
        ll.addWidget(search)
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setStyleSheet("QTreeWidget{border:none;}")
        self._tree.itemClicked.connect(self._on_click)
        ll.addWidget(self._tree)
        layout.addWidget(left)

        # Center: node detail
        self._detail = NodeDetail()
        layout.addWidget(self._detail, stretch=1)

        # Right: properties
        self._props = PropertyPanel()
        layout.addWidget(self._props)

    def _on_click(self, item, col):
        node_id = item.data(0, Qt.UserRole)
        if node_id:
            self.node_selected.emit(node_id)
            self._ctrl.select_node(node_id)

    def load_project_ir(self, ir_path: str):
        self._tree.clear()
        import json
        try:
            with open(ir_path, encoding="utf-8") as f:
                ir = json.load(f)
        except Exception:
            return
        for ch in ir.get("chapters", []):
            ch_item = QTreeWidgetItem([f"{ch['id']} {ch.get('title', '')}"])
            ch_item.setData(0, Qt.UserRole, None)
            for node in ch.get("nodes", []):
                n_item = QTreeWidgetItem([f"{node['id']} {node.get('purpose', '')[:40]}"])
                n_item.setData(0, Qt.UserRole, node["id"])
                ch_item.addChild(n_item)
            self._tree.addTopLevelItem(ch_item)
            ch_item.setExpanded(True)

    def show_node(self, node: dict):
        self._detail.set_node(node)
        self._props.set_properties({
            "ID": node.get("id", ""),
            "Chapter": node.get("chapter_id", ""),
            "Duration": f"{node.get('duration_sec', 0)}s",
            "Beat Type": node.get("beat_type", ""),
            "Has Hook": "Yes" if node.get("hook", "").strip() else "No",
            "Has Shot": "Yes" if node.get("shot_plan", "").strip() else "No",
        })
        tags = [v[:40] for v in [node.get("purpose", ""), node.get("visual_goal", "")] if v.strip()]
        self._detail.set_info_pool(tags)
