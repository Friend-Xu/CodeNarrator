"""modification resolver 测试 — C-084 Modification Resolver Compatibility Patch。

验收映射:
  F1 中文数字章节解析（三→3、十→10、二十三→23，覆盖一~九十九）
  F2 阿拉伯数字路径保持（第3章 → ch_03）
  F3 keyword path 保持（英文关键词匹配标题，行为不变）
  F4 resolve_target 集成：契约测试表 4 用例
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.modules.modification.resolver import _tokens, resolve_target


# ── F1/F2 token 提取（_tokens 纯函数）────────────────────────────

class TestTokens:
    def test_arabic_numeral(self):
        assert "ch_03" in _tokens("把第3章讲浅一点")
        assert "ch_10" in _tokens("第 10 章重新解释")

    def test_single_cn_digit(self):
        assert _tokens("把第三章讲浅一点") == ["ch_03"]
        assert _tokens("把第一章缩短") == ["ch_01"]
        assert _tokens("第九章") == ["ch_09"]

    def test_ten_forms(self):
        assert _tokens("把第十章缩短一点") == ["ch_10"]
        assert _tokens("第十一章") == ["ch_11"]

    def test_tens_forms(self):
        assert _tokens("第二十章") == ["ch_20"]
        assert _tokens("第二十三章重新解释") == ["ch_23"]
        assert _tokens("第九十九章") == ["ch_99"]

    def test_out_of_range_rejected(self):
        assert "ch_100" not in _tokens("第一百章")
        assert "ch_00" not in _tokens("第零章")

    def test_english_tokens_kept(self):
        toks = _tokens("把 Agent Boundary 讲浅一点")
        assert "agent" in toks and "boundary" in toks
        assert toks == ["agent", "boundary"]

    def test_no_chapter_mention(self):
        assert _tokens("把这段讲浅一点") == []


# ── F4 resolve_target 集成（契约测试表）──────────────────────────

def _mk_ws(ws: Path, n_chapters: int = 25) -> None:
    import json
    (ws / "planning").mkdir(parents=True)
    (ws / "scenes").mkdir()
    ir = {"chapters": [
        {"id": f"ch_{i:02d}", "title": f"主题{i:02d}"}
        for i in range(1, n_chapters + 1)]}
    ir["chapters"][2]["title"] = "Agent Boundary 权限模型"  # ch_03 keyword path
    (ws / "planning" / "project_ir.json").write_text(
        json.dumps(ir, ensure_ascii=False), encoding="utf-8")
    steps = [{"step_id": f"ch_{i:02d}_s01",
              "title": f"主题{i:02d} 场景", "narration_ref": f"n_{i:02d}_01"}
             for i in range(1, n_chapters + 1)]
    plan = {"chapters": [
        {"id": f"ch_{i:02d}", "steps": [steps[i - 1]]}
        for i in range(1, n_chapters + 1)]}
    (ws / "scenes" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    script = {"sections": [{"narration": [
        {"id": f"n_{i:02d}_01", "text": f"主题{i:02d} 的讲解内容。"}
        for i in range(1, n_chapters + 1)]}]}
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")


class TestResolveContract:
    # C-084 验收 = 中文数字可解析（不 unresolved）。解析层级遵循既有
    # scene 优先语义（#5 章→scene 策略暂不处理，Post-Beta Backlog）——
    # 断言"命中 ch_XX 范围"而非锁定 level。

    def test_chinese_numeral_chapter(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_ws(ws)
        r = resolve_target(str(ws), "把第三章讲浅一点")
        assert r["unresolved"] is False
        assert r["target"]["ref"].startswith("ch_03")

    def test_ten_chapter(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_ws(ws)
        r = resolve_target(str(ws), "把第十章缩短一点")
        assert r["unresolved"] is False
        assert r["target"]["ref"].startswith("ch_10")

    def test_twenty_three_chapter(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_ws(ws)
        r = resolve_target(str(ws), "第23章重新解释")
        assert r["unresolved"] is False
        assert r["target"]["ref"].startswith("ch_23")

    def test_keyword_path_kept(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_ws(ws)
        r = resolve_target(str(ws), "把 Agent Boundary 讲浅一点")
        assert r["unresolved"] is False
        assert r["target"]["ref"] == "ch_03"  # 标题命中，行为不变

    def test_unresolved_no_match(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_ws(ws)
        r = resolve_target(str(ws), "把不存在的主题讲浅一点")
        assert r["unresolved"] is True
