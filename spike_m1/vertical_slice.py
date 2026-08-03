"""M1 Vertical Slice（垂直切片）— 单步最小闭环验证。

切片链路（教程第九步）：
  建项目 → 导入素材 → 素材请求 → 生成一个 Step → 步审阅
  → 发起修订 → 产生提案 → 确认 → 版本更新 → 预览刷新

验证指标：
  - 版本化写入（generated_from 带版本）
  - stale 纯计算（无 mark_stale，依赖版本差）
  - Revision Cost：单步反馈 → 只重生成该步下游，material 等无关资产 mtime/version 不变
  - 素材缺失不阻塞（AssetRequirement 派生视图 requested → 生成照常）
"""

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spike_m1.core.artifacts import ArtifactStore
from spike_m1.services import materialize, scene_plan, script
from spike_m1.renderers import html_renderer

WS = Path(__file__).resolve().parent / "workspace"


def snapshot_mtimes(store: ArtifactStore) -> dict:
    return {a: (store.read(a) or {}).get("version") for a in store.all_artifacts()}


def step(label: str):
    print(f"\n{'=' * 64}\n▶ {label}\n{'=' * 64}")


def main() -> int:
    shutil.rmtree(WS, ignore_errors=True)
    store = ArtifactStore(str(WS))

    # 1. 建项目（workspace 初始化）+ 2. 导入素材
    step("1+2. 建项目 → 导入素材（collect_material）")
    sample = WS / "sample.md"
    sample.write_text("# Claude Code 六种权限模式\n\n"
                      "Claude Code 提供六种权限模式：Default、Accept Edits、Plan、"
                      "Bypass Permissions、Plan + Bypass、Full Access。"
                      "它们控制 Agent 如何访问和修改项目。", encoding="utf-8")
    r = materialize.collect(str(sample), store)
    print(f"material v{r['version']}: {r['title']}")

    # 3. 素材请求（AssetRequirement 派生视图；缺失不阻塞）
    step("3. 素材请求（AssetRequirement 派生视图）")
    reqs = materialize.asset_requirements(store)
    for q in reqs:
        print(f"  {q['asset_id']}: {q['description']}  status={q['status']}  "
              f"referenced_by={q['referenced_by']}")
    print("  → 素材缺失不阻塞生成（A-001：占位符渲染、素材后补）")

    # 4. 生成一个 Step（script v1）
    step("4. 生成一个 Step（write_script → script v1）")
    r = script.write_script(r["title"], store, step_id="n_001", intent="explain")
    print(f"script v{r['version']} · step n_001 · intent=explain")
    print(f"  narration: {r['step']['narration'][:60]}…")

    # 5. 场景生成（Scene Planning 链路）
    step("5. 场景生成（plan_scene → scene v1）")
    r = scene_plan.plan_scene(store, step_id="n_001")
    print(f"scene v{r['version']} · type={r['scene']['type']} · selection={r['selection']}")

    # 6. 渲染预览
    step("6. 渲染预览（render_scene → preview v1）")
    r = html_renderer.render_scene(store, step_id="n_001")
    print(f"preview v{r['version']} → {r['path']}")

    # 7. 步审阅（只读）
    step("7. 步审阅（StepCard 只读投影）")
    sc = store.read("script")
    s = sc["content"]["steps"][0]
    print(f"  Step {s['id']} | {s['purpose']['intent']} | {s['duration_sec']}s | "
          f"status={sc['status']} | stale={store.is_stale('script')}")
    print(f"  narration: {s['narration']}")

    # 8+9. 发起修订 → 提案 → 确认（Revision Proposal → apply）
    step("8+9. 发起修订 → 提案 → 确认")
    before = snapshot_mtimes(store)
    impact = script.revise_step(store, "n_001", "narration",
                                "更口语化：Claude Code 的权限模式一共有六种，"
                                "按你的工作流选一种就行。")
    print(f"  [propose] 影响范围: {impact['impact']}")
    assert store.is_stale("scene"), "scene 应因 script v2 而 stale"
    assert not store.is_stale("preview"), ("preview 单跳语义：scene 未变时 preview 不 stale"
                                           "（Runtime-State 3.0 直接依赖版本差）")
    print(f"  [computed] stale: scene={store.is_stale('scene')} "
          f"preview={store.is_stale('preview')}（单跳：scene 未重生成前 preview 暂不失效）")
    print(f"  [apply] 确认 → script v{impact['version']}")

    # 10. Regeneration Planner：只重生成受影响下游（级联失效自然时点）
    step("10. 版本更新 + 预览刷新（Regeneration Planner）")
    plan = store.regeneration_plan("script")
    print(f"  重生成计划（script 变更 → 下游）: {plan}")
    for a in plan:
        if a == "scene":
            scene_plan.plan_scene(store, step_id="n_001")
            assert store.is_stale("preview"), "scene v2 → preview 级联 stale"
            print("  scene v2 → preview 级联 stale ✓")
        elif a == "preview":
            html_renderer.render_scene(store, step_id="n_001")
            assert not store.is_stale("preview"), "preview v2 后应无 stale"

    after = snapshot_mtimes(store)

    # 11. Revision Cost 验证
    step("11. Revision Cost 验证（单步反馈 → 只重生成该步下游）")
    changed = [a for a in before if before[a] != after.get(a)]
    unchanged = [a for a in before if before[a] == after.get(a)]
    print(f"  版本更新: {changed}")
    print(f"  版本不变: {unchanged}")
    assert set(changed) == {"script", "scene", "preview"}, \
        f"期望只更新 script/scene/preview，实际 {changed}"
    assert "material" in unchanged, "material 不应被重生成"

    fresh = store.read("preview")
    print(f"\n  preview v{fresh['version']} narration 已刷新: "
          f"{'更口语化' in fresh['content']['html']}")

    step("✅ 垂直切片闭环通过：素材→单步→审阅→修订→提案→确认→版本→预览，Revision Cost 达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
