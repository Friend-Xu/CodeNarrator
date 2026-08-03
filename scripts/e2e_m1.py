"""M1 端到端验收 — 六种权限模式素材 → 脚本 + 每步画面预览 + 三指标 + Revision Cost。

验收标准（方案书第九章 M1）：
- 一篇文章 → 5 分钟脚本 + 每步画面预览，全程对话协作完成（工具直通模拟 Agent 协作）
- 三指标：Scene Type Coverage（unknown ≤ 20%）/ Element Stability（90% step kind ≤ 5）
  / Renderer Exception Rate（renderer 特殊分支数，增多 = Scene IR 太弱）
- Revision Cost：单步反馈 → 只重生成该步下游，其他资产 mtime 不变
"""

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools

WS = Path(__file__).resolve().parent.parent / "workspace" / "permission_modes"

ARTICLE = """# Claude Code 六种权限模式

Claude Code 提供六种权限模式，控制 Agent 如何访问和修改你的项目。

## 模式一：Default（默认）
自动允许读取类操作，修改和破坏性操作逐次询问。适合日常使用。

## 模式二：Accept Edits
在 Default 基础上，编辑操作也自动允许。修改前仍然会请求确认。

## 模式三：Plan
完全只读模式，只允许读取和分析，不执行任何修改。适合审查阶段。

## 模式四：Bypass Permissions
跳过权限系统，所有操作自动允许。需要你主动启用。

## 模式五：Plan + Bypass
只读加上完全放行，适合只做分析不落盘的任务。

## 模式六：Full Access
完全访问，所有命令自动允许，包括破坏性命令。仅在沙箱中使用。

## 总结
权限从紧到松依次是：Plan、Default、Accept Edits、Bypass Permissions、Full Access。
对比两种模式的差异，看看你的工作流适合哪一种。
"""


def main() -> int:
    shutil.rmtree(WS, ignore_errors=True)
    tools._workspace_dir = str(WS)
    if os.environ.get("E2E_TEMPLATE"):
        tools._llm = lambda: None  # 模板确定性模式；默认走真实 LLM（config 路由）

    def j(fn, *a, **kw):
        return json.loads(fn(*a, **kw))

    (WS / "article.md").parent.mkdir(parents=True, exist_ok=True)
    (WS / "article.md").write_text(ARTICLE, encoding="utf-8")

    print("=" * 60)
    print("M1 端到端验收 · 六种权限模式")
    print("=" * 60)

    # 1. 素材收集
    r = j(tools.collect_material, str(WS / "article.md"))
    print(f"[1] collect_material → ok={r['ok']} facts={r.get('facts')}")

    # 2. 大纲 3 版 + 选择（对话协作：提案 → 确认）
    r = j(tools.propose_outline, target_sec=180)
    print(f"[2] propose_outline → {len(r['versions'])} 版")
    j(tools.select_outline, 0)

    # 3. 脚本初稿
    r = j(tools.write_script)
    print(f"[3] write_script → v{r.get('version')}")

    # 4. 每步场景 + 预览（M3 Phase 1：Scene 创建治理——候选 → Proposal → accept）
    steps = tools._store().read("script")["content"]["chapters"][0]["steps"]
    scene_types = []
    kind_sets = []
    for s in steps:
        before_v = tools._store().current_version("scene")
        r = j(tools.propose_scene, s["id"])
        assert r["need_user_confirm"]
        assert tools._store().current_version("scene") == before_v  # propose 不落盘
        r = j(tools.accept_scene, r["proposal_id"])
        assert r["ok"] and r["version"] == before_v + 1  # Human accept 才落资产
        scene = tools._store().read("scene")
        assert scene["generated_from"][0]["artifact"] == "script"  # 治理落点
        scene_types.append(scene["content"]["type"])
        kinds = [b["kind"] for b in scene["content"].get("body", [])]
        kind_sets.append(set(kinds))
        j(tools.render_preview, s["id"])
    print(f"[4] 场景 ×{len(scene_types)} + 预览 ×{len(scene_types)} "
          f"→ types={sorted(set(scene_types))}")

    # 4.5 Voice/Visual 创作决策（M3 Phase 2：Demo Moment——人可见的创作选择）
    r = j(tools.propose_voice_identity)
    assert r["need_user_confirm"] and len(r["candidates"]) == 3
    r = j(tools.accept_voice_identity, r["proposal_id"], "zh-CN-YunxiNeural")
    assert r["ok"] and r["version"] == 1
    r = j(tools.propose_visual_direction)  # scene 已确认 → 锚点通过
    assert r["need_user_confirm"] and len(r["candidates"]) == 4
    r = j(tools.accept_visual_direction, r["proposal_id"], "minimal")
    assert r["ok"] and r["version"] == 1
    print("[4.5] 创作决策：Voice Identity + Visual Direction 经 Proposal 确认（Human 拥有选择权）")

    # 4.6 Decision History（M3 Phase 3：C-035 provenance ledger）
    from src.services import decision_log
    entries = decision_log.recent(tools._store().root)
    assert len(entries) >= 2  # voice_identity + visual_direction 已 accept
    assert all(e["origin"] == "human" for e in entries)
    assert all(tools._store().root.joinpath("session", "decision_log.jsonl")
               for e in entries)
    print(f"[4.6] Decision History：{len(entries)} 条已接受决策（provenance ledger）")

    # 5. 单步反馈 → 候选生成（A-007）→ 提案 → 确认（Revision Cost）
    target = steps[1]["id"]
    r = j(tools.rewrite_script_step_narration, target, "更口语化")
    assert r["ok"], f"候选生成失败: {r.get('error')}"
    if os.environ.get("E2E_TEMPLATE"):
        assert r["candidate"]["old_value"] == r["candidate"]["new_value"]  # 模板 → 候选=原文
        assert "模板模式" in r["warning"]
    else:
        assert r["candidate"]["old_value"] != r["candidate"]["new_value"]  # live → 真实候选
        assert "warning" not in r, r.get("warning")
    assert r["validation"]["entity_integrity"] == "pass"
    assert r["validation"]["source_constraint"] == "checked"
    prop = j(tools.propose_revision, target, "narration", r["candidate"]["new_value"])
    assert prop["need_user_confirm"]
    assert prop["target"] == {"artifact_id": "script", "step_id": target, "field": "narration"}
    # payload 随提案承载（C-022）：与候选生成结果一致，模式无关
    assert prop["payload"]["old_value"] == r["candidate"]["old_value"]
    assert prop["payload"]["new_value"] == r["candidate"]["new_value"]
    before = {a: tools._store().current_version(a) for a in tools._store().all_artifacts()}
    j(tools.apply_revision, prop["proposal_id"])
    plan = tools._store().regeneration_plan("script")
    for a in plan:
        if a == "scene":
            r = j(tools.propose_scene, target)
            j(tools.accept_scene, r["proposal_id"])
        elif a == "preview":
            j(tools.render_preview, target)
    after = {a: tools._store().current_version(a) for a in tools._store().all_artifacts()}
    changed = {a for a in before if before[a] != after[a]}
    print(f"[5] 修订 {target} → 重生成计划 {plan} → 版本更新 {sorted(changed)}")

    # ── 三指标 ──────────────────────────────────────────
    print("\n" + "=" * 60)
    print("三指标统计")
    print("=" * 60)

    known = {"statement", "comparison", "code", "flow", "timeline", "summary"}
    unknown = [t for t in scene_types if t not in known]
    coverage = 1 - len(unknown) / max(len(scene_types), 1)
    print(f"[指标1] Scene Type Coverage = 1 - {len(unknown)}/{len(scene_types)} "
          f"= {coverage:.2%}  (要求 > 80%)")
    assert coverage > 0.8, "Scene Type Coverage 失败"

    ok_kinds = sum(1 for k in kind_sets if len(k) <= 5)
    print(f"[指标2] Element Stability = {ok_kinds}/{len(kind_sets)} step 使用 kind ≤ 5 种"
          f"  (要求 ≥ 90%)")
    assert ok_kinds / max(len(kind_sets), 1) >= 0.9, "Element Stability 失败"

    renderer_dir = Path(__file__).resolve().parents[1] / "src" / "renderers"
    special_branches = sum(
        line.count("if scene") + line.count("scene.get")
        for p in renderer_dir.rglob("*.py")
        for line in p.read_text(encoding="utf-8").splitlines())
    print(f"[指标3] Renderer Exception Rate = {special_branches} 处 if scene 特殊分支"
          f"  (增多 = Scene IR 太弱)")
    assert special_branches <= 20, "Renderer Exception Rate 过高"

    # Revision Cost 断言
    print(f"[指标4] Revision Cost：只更新 {sorted(changed)}，其他资产版本不变")
    assert changed == {"script", "scene", "preview"}, f"期望 script/scene/preview，实际 {changed}"

    # 6. Media 链：audio → subtitle（M2 Commit 3/4：Storyboard → Media → Subtitle）
    r = j(tools.generate_audio, target)
    assert r["ok"] and r["artifact_id"] == f"audio_{target}"
    r = j(tools.generate_subtitle, target)
    assert r["ok"] and r["artifact_id"] == f"subtitle_{target}"
    sub = tools._store().read(f"subtitle_{target}")
    assert sub["generated_from"] == [{"artifact": f"audio_{target}", "version": 1}]  # C-026
    actual = tools._store().read(f"audio_{target}")["content"]["actual_duration"]
    last_end = max(s["end"] for s in sub["content"]["segments"])
    assert last_end <= actual  # S-003：字幕时间来自 TTS 边界，非 storyboard
    print(f"[6] Media 链：audio v1 → subtitle v1（{r['segment_count']} 段，end {last_end}s ≤ actual {actual}s）")

    # 7. QualitySnapshot 观察（M2 Commit 5：observation 非 authority，无 score/level）
    r = j(tools.evaluate_quality, "script")
    assert r["ok"] and r["belongs_to"]["artifact_id"] == "script"
    assert r["belongs_to"]["artifact_version"] == 2  # 第 5 段修订后 script v2
    cur = tools._store().root / "quality" / "current.json"
    assert cur.exists()
    assert "score" not in r and "level" not in r  # 不做评分/分级
    print(f"[7] QualitySnapshot：{r['snapshot_id']} → {r['warning_count']} warnings（观察非阻断）")

    # 8. Export 两阶段事务（M2 Commit 6：propose 不落资产 → apply 创建 final 注册）
    before = {a: tools._store().current_version(a) for a in tools._store().all_artifacts()}
    r = j(tools.propose_finalize)
    assert r["need_user_confirm"] and r["risk"] == "high"
    after = {a: tools._store().current_version(a) for a in tools._store().all_artifacts()}
    assert before == after, "E-001：propose_finalize 不落资产"
    r = j(tools.apply_finalize, r["proposal_id"])
    assert r["ok"] and r["artifact_id"] == "final" and r["version"] == 1
    fin = tools._store().read("final")
    assert fin["status"] == "approved"  # apply 即 Human 确认
    assert fin["generated_from"]  # E-003：依赖边带版本
    assert (tools._store().root / fin["content"]["path"]).exists()  # 版本化 manifest
    print(f"[8] Export：propose 无变化 → final v1（{len(fin['generated_from'])} 项依赖注册）")

    print("\n✅ M1 端到端验收通过：一篇文章 → 脚本 + 每步预览 + 三指标 + Revision Cost + Media 链 + Quality 观察 + Export 事务")
    return 0


if __name__ == "__main__":
    sys.exit(main())
