"""Planning stage page — IR nodes table + chapter tree + validation."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QTableWidget, QTableWidgetItem, QPushButton, QHeaderView, QTextEdit,
    QAbstractItemView,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor


class PlanningPage(QWidget):
    run_stage = Signal(str)

    STAGE_NEXT = "compile_storyboard"

    def __init__(self):
        super().__init__()
        self._all_nodes = []
        self._ir = None
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # left: chapter tree + stats
        left = QWidget()
        left.setFixedWidth(220)
        left.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)
        ll.addWidget(self._section("章节"))
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setStyleSheet("border:none;")
        self._tree.currentItemChanged.connect(self._on_chapter_selected)
        ll.addWidget(self._tree)

        self._stats = QLabel("")
        self._stats.setWordWrap(True)
        self._stats.setStyleSheet("color:#8B7E6A; font-size:11px; padding-top:8px;")
        ll.addWidget(self._stats)
        layout.addWidget(left)

        # center: node table + detail
        center = QWidget()
        center.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(10, 10, 10, 10)
        cl.setSpacing(6)

        cl.addWidget(self._section("节点"))
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["编号", "类型", "旁白 / 钩子", "分镜"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.currentCellChanged.connect(self._on_node_selected)
        self._table.setStyleSheet("border:none;")
        self._table.setColumnWidth(0, 70)
        self._table.setColumnWidth(1, 60)
        cl.addWidget(self._table, stretch=2)

        self._detail = QTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMaximumHeight(160)
        self._detail.setStyleSheet(
            "border:1px solid #E5E0D5; border-radius:4px; background:#FAF8F5; font-size:12px;")
        cl.addWidget(self._detail)
        layout.addWidget(center, stretch=1)

        # right: properties + actions
        right = QWidget()
        right.setFixedWidth(240)
        right.setStyleSheet("background:#FFFFFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)

        rl.addWidget(self._section("节点属性"))
        self._props = QTextEdit()
        self._props.setReadOnly(True)
        self._props.setStyleSheet(
            "border:1px solid #E5E0D5; border-radius:4px; background:#FAF8F5; font-size:12px;")
        rl.addWidget(self._props)

        self._validate_btn = QPushButton("验证 IR")
        self._validate_btn.clicked.connect(self._validate)
        rl.addWidget(self._validate_btn)

        self._validate_result = QLabel("")
        self._validate_result.setWordWrap(True)
        self._validate_result.setStyleSheet("color:#8B7E6A; font-size:11px;")
        rl.addWidget(self._validate_result)

        rl.addStretch()

        rl.addWidget(self._section("管线"))
        nl = QLabel("compile_storyboard\nScene plan + script + outline")
        nl.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        rl.addWidget(nl)
        btn = QPushButton("开始编排")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(lambda: self.run_stage.emit(self.STAGE_NEXT))
        rl.addWidget(btn)
        layout.addWidget(right)

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionTitle")
        return lbl

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        ir_path = ws / "planning" / "project_ir.json"

        import json
        if ir_path.exists():
            self._ir = json.loads(ir_path.read_text("utf-8"))
            self._load_from_ir()
        else:
            self._load_from_legacy(ws)

    def _load_from_ir(self):
        self._tree.clear()
        total_nodes = 0
        for ch in self._ir.get("chapters", []):
            nodes = ch.get("nodes", [])
            total_nodes += len(nodes)
            hooks = sum(1 for n in nodes if n.get("hook", "").strip())
            shots = sum(1 for n in nodes if n.get("shot_plan", "").strip())
            item = QTreeWidgetItem([
                f"{ch.get('id', '?')}  {ch.get('title', '')[:16]}"
            ])
            item.setData(0, Qt.UserRole, ch.get("id"))
            item.setToolTip(0, f"{len(nodes)} 节点 | {hooks} 钩子 | {shots} 分镜")
            self._tree.addTopLevelItem(item)

        self._all_nodes = []
        for ch in self._ir.get("chapters", []):
            for n in ch.get("nodes", []):
                self._all_nodes.append(n)

        hooked = sum(1 for n in self._all_nodes if n.get("hook", "").strip())
        shot = sum(1 for n in self._all_nodes if n.get("shot_plan", "").strip())
        ctype = self._ir.get("content_type", "general")
        audience = self._ir.get("target_audience", "")
        self._stats.setText(
            f"类型: {ctype}\n"
            f"节点: {total_nodes} | 钩子: {hooked} | 分镜: {shot}\n"
            f"受众: {audience[:30] or '未指定'}"
        )
        self._populate_table(self._all_nodes)

    def _load_from_legacy(self, ws):
        """Fallback: build display from outline.json + script.json (pre-IR format)."""
        import json
        outline_path = ws / "planning" / "outline.json"
        script_path = ws / "planning" / "script.json"

        if not outline_path.exists():
            self._tree.clear()
            self._table.setRowCount(0)
            self._detail.clear()
            self._props.clear()
            self._stats.setText("暂无大纲数据。请先运行大纲规划。")
            return

        outline = json.loads(outline_path.read_text("utf-8"))
        nar_map = {}
        if script_path.exists():
            script = json.loads(script_path.read_text("utf-8"))
            for sec in script.get("sections", []):
                for n in sec.get("narration", []):
                    nar_map[n["id"]] = n

        self._tree.clear()
        total_steps = 0
        for ch in outline.get("chapters", []):
            steps = ch.get("steps", [])
            total_steps += len(steps)
            item = QTreeWidgetItem([
                f"{ch.get('chapter_id', '?')}  {ch.get('title', '')[:16]}"
            ])
            item.setData(0, Qt.UserRole, ch.get("chapter_id"))
            item.setToolTip(0, f"{len(steps)} 步")
            self._tree.addTopLevelItem(item)

        # Build synthetic nodes from outline steps
        self._all_nodes = []
        for ch in outline.get("chapters", []):
            for s in ch.get("steps", []):
                nid = s.get("narration_ref", s.get("step_id", ""))
                nar = nar_map.get(nid, {})
                self._all_nodes.append({
                    "id": s.get("step_id", ""),
                    "chapter_id": ch.get("chapter_id", ""),
                    "beat_type": "narration",
                    "purpose": s.get("visual_goal", "")[:60],
                    "narration_text": nar.get("text", "")[:200],
                    "hook": "",
                    "payoff": "",
                    "visual_goal": s.get("visual_goal", ""),
                    "shot_plan": "",
                    "duration_sec": s.get("duration_sec", nar.get("target_seconds", 8)),
                })

        self._stats.setText(
            f"类型: 旧格式 (outline.json)\n"
            f"步数: {total_steps}\n"
            f"提示: 重新运行大纲规划可生成新格式 IR"
        )
        self._populate_table(self._all_nodes)

    def _populate_table(self, nodes):
        self._table.setRowCount(len(nodes))
        for row, n in enumerate(nodes):
            sid = QTableWidgetItem(n.get("id", ""))
            sid.setToolTip(n.get("id", ""))

            btype = n.get("beat_type", "narration")
            stype = QTableWidgetItem(btype)

            nar = (n.get("narration_text", "") or n.get("purpose", ""))[:80]
            hook = n.get("hook", "")
            text = nar if nar else hook[:80]
            combined = QTableWidgetItem(text)
            combined.setToolTip(f"旁白: {nar}\n钩子: {hook}\nPayoff: {n.get('payoff', '')}")

            shot = QTableWidgetItem((n.get("shot_plan", "") or "")[:60])
            shot.setToolTip(n.get("shot_plan", "") or "(无分镜)")

            self._table.setItem(row, 0, sid)
            self._table.setItem(row, 1, stype)
            self._table.setItem(row, 2, combined)
            self._table.setItem(row, 3, shot)

            if hook.strip():
                for col in range(4):
                    self._table.item(row, col).setBackground(QColor("#EDF0F8"))
            elif n.get("shot_plan", "").strip():
                self._table.item(row, 3).setBackground(QColor("#F8F4ED"))

        if nodes:
            self._table.selectRow(0)

    def _on_chapter_selected(self, current, _prev):
        if not current or not self._all_nodes:
            return
        ch_id = current.data(0, Qt.UserRole)
        nodes = [n for n in self._all_nodes if n.get("chapter_id") == ch_id]
        self._populate_table(nodes)

    def _on_node_selected(self, row, _col):
        if row < 0:
            return
        # Determine which filtered set we're viewing
        table_nodes = self._all_nodes
        if self._tree.currentItem():
            ch_id = self._tree.currentItem().data(0, Qt.UserRole)
            table_nodes = [n for n in self._all_nodes if n.get("chapter_id") == ch_id]
        if row >= len(table_nodes):
            return
        n = table_nodes[row]

        dur = n.get("duration_sec", 8)
        nar = n.get("narration_text", "")
        hook = n.get("hook", "")
        payoff = n.get("payoff", "")
        vgoal = n.get("visual_goal", "")
        shot = n.get("shot_plan", "")

        detail_parts = []
        if nar:
            detail_parts.append(f"旁白 ({dur}s):\n{nar[:300]}")
        if hook:
            detail_parts.append(f"钩子:\n  {hook}")
        if payoff:
            detail_parts.append(f"回应:\n  {payoff}")
        if vgoal:
            detail_parts.append(f"画面目标: {vgoal}")
        if shot:
            detail_parts.append(f"分镜:\n  {shot[:200]}")
        self._detail.setHtml(
            "<style>b{color:#B08D57;}</style>"
            + "<br><br>".join(
                f"<b>{p.split(':')[0]}</b><br>{':'.join(p.split(':')[1:])}"
                for p in detail_parts
            ).replace("\n", "<br>")
        )

        props = []
        props.append(f"ID: {n.get('id', '')}")
        props.append(f"章节: {n.get('chapter_id', '')}")
        props.append(f"类型: {n.get('beat_type', 'narration')}")
        props.append(f"时长: {dur}s")
        if n.get("hook_resolved_at"):
            props.append(f"钩子解决于: {n['hook_resolved_at']}")
        if n.get("depends_on"):
            props.append(f"依赖: {', '.join(n['depends_on'])}")
        self._props.setPlainText("\n".join(props))

    def _validate(self):
        if not self._ir:
            return
        try:
            from src.modules.axis_planner.validator import validate_project_ir, format_results
            from src.models.narrative_ir import ProjectIR
            ir = ProjectIR(**self._ir)
            errors = validate_project_ir(ir)
            self._validate_result.setText(format_results(errors))
        except Exception as e:
            self._validate_result.setText(f"Validation error: {e}")
