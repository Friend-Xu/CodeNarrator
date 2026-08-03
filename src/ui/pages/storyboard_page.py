"""Storyboard stage page — step cards from scene_plan.json."""

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QScrollArea, QPushButton, QFrame,
)
from PySide6.QtCore import Qt, Signal


class StepCard(QFrame):
    def __init__(self, step: dict):
        super().__init__()
        self.setObjectName("stepCard")
        self.setStyleSheet(
            "QFrame#stepCard{background:#FFF; border:1px solid #E5E0D5; "
            "border-radius:6px; border-left:3px solid #D5CFC5;}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        sid = QLabel(step.get("step_id", ""))
        sid.setStyleSheet("font-family:monospace; font-size:11px; color:#8B7E6A; font-weight:600;")
        hdr.addWidget(sid)

        stype = step.get("type", "text")
        badge = QLabel(stype)
        if stype == "diagram":
            badge.setStyleSheet(
                "background:#E8DFD0; color:#8B6D3B; border-radius:3px; "
                "padding:1px 8px; font-size:10px; font-weight:600;")
            self.setStyleSheet(
                "QFrame#stepCard{background:#FFF; border:1px solid #E5E0D5; "
                "border-radius:6px; border-left:3px solid #B08D57;}")
        else:
            badge.setStyleSheet(
                "background:#F0EDE8; color:#8B7E6A; border-radius:3px; "
                "padding:1px 8px; font-size:10px;")
        hdr.addWidget(badge)
        hdr.addStretch()

        ref = step.get("narration_ref", "")
        if ref:
            refl = QLabel(ref)
            refl.setStyleSheet("color:#AAA59D; font-size:10px; font-family:monospace;")
            hdr.addWidget(refl)

        layout.addLayout(hdr)

        title = step.get("title", "")
        if title:
            tl = QLabel(title)
            tl.setWordWrap(True)
            tl.setStyleSheet("color:#2C2416; font-size:13px; padding:4px 0;")
            layout.addWidget(tl)

        nar = step.get("narration_text", "")
        if nar:
            nl = QLabel(nar[:200])
            nl.setWordWrap(True)
            nl.setStyleSheet("color:#8B7E6A; font-size:11px; font-style:italic;")
            layout.addWidget(nl)


class StoryboardPage(QWidget):
    run_stage = Signal(str)
    STAGE_NEXT = "enrich_content"

    def __init__(self):
        super().__init__()
        self._chapters = []
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # left: chapter tree
        left = QWidget()
        left.setFixedWidth(200)
        left.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)
        ll.addWidget(self._section("章节"))
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setStyleSheet("border:none;")
        self._tree.currentItemChanged.connect(self._on_chapter_selected)
        ll.addWidget(self._tree)
        layout.addWidget(left)

        # center: scrollable step cards
        center = QWidget()
        center.setStyleSheet("background:#F5F2ED; border:1px solid #E5E0D5; border-radius:8px;")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet("border:none; background:transparent;")

        self._card_container = QWidget()
        self._card_container.setStyleSheet("background:transparent;")
        self._card_layout = QVBoxLayout(self._card_container)
        self._card_layout.setContentsMargins(12, 12, 12, 12)
        self._card_layout.setSpacing(8)
        self._card_layout.addStretch()

        self._scroll.setWidget(self._card_container)
        cl.addWidget(self._scroll)
        layout.addWidget(center, stretch=1)

        # right: stats + next
        right = QWidget()
        right.setFixedWidth(220)
        right.setStyleSheet("background:#FFF; border:1px solid #E5E0D5; border-radius:8px;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)
        rl.addWidget(self._section("统计"))
        self._stats = QLabel("---")
        self._stats.setWordWrap(True)
        self._stats.setStyleSheet("color:#6B5D4A; font-size:12px;")
        rl.addWidget(self._stats)
        rl.addStretch()
        rl.addWidget(self._section("管线"))
        nl = QLabel("enrich_content\nLLM enriches each step with HTML")
        nl.setStyleSheet("color:#6B5D4A; font-size:12px; padding:4px 0;")
        rl.addWidget(nl)
        btn = QPushButton("开始富集")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(lambda: self.run_stage.emit(self.STAGE_NEXT))
        rl.addWidget(btn)
        layout.addWidget(right)

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionTitle")
        return lbl

    def _clear_cards(self):
        while self._card_layout.count() > 1:
            child = self._card_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def _show_cards(self, 步, nar_map=None):
        self._clear_cards()
        for s in 步:
            sc = dict(s)
            ref = s.get("narration_ref", "")
            if nar_map and ref in nar_map:
                sc["narration_text"] = nar_map[ref]
            self._card_layout.insertWidget(self._card_layout.count() - 1, StepCard(sc))

    def _on_chapter_selected(self, current, _prev):
        if not current:
            return
        ch_id = current.data(0, Qt.UserRole)
        filtered = [s for s in self._all_步 if s.get("_chapter_id") == ch_id]
        self._show_cards(filtered, self._nar_map)

    def load(self, workspace_dir: str):
        ws = Path(workspace_dir)
        sp_path = ws / "scenes" / "scene_plan.json"
        script_path = ws / "planning" / "script.json"

        if not sp_path.exists():
            self._tree.clear()
            self._clear_cards()
            self._stats.setText("No scene_plan.json yet.\nRun compile_storyboard first.")
            return

        import json
        sp = json.loads(sp_path.read_text("utf-8"))
        self._chapters = sp.get("chapters", [])

        self._nar_map = {}
        if script_path.exists():
            script = json.loads(script_path.read_text("utf-8"))
            for sec in script.get("sections", []):
                for n in sec.get("narration", []):
                    self._nar_map[n["id"]] = n.get("text", "")

        self._tree.clear()
        self._all_步 = []
        for ch in self._chapters:
            步 = ch.get("steps", [])
            item = QTreeWidgetItem([f"{ch.get('chapter_id', '?')}  {len(步)} 步"])
            item.setData(0, Qt.UserRole, ch.get("chapter_id"))
            self._tree.addTopLevelItem(item)
            for s in 步:
                s["_chapter_id"] = ch.get("chapter_id")
            self._all_步.extend(步)

        self._show_cards(self._all_步, self._nar_map)

        text_n = sum(1 for s in self._all_步 if s.get("type") == "text")
        diag_n = sum(1 for s in self._all_步 if s.get("type") == "diagram")
        self._stats.setText(
            f"总步数: {len(self._all_步)}\n"
            f"文本: {text_n}\n图表: {diag_n}\n"
            f"章节: {len(self._chapters)}")
