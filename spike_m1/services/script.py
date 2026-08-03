"""脚本写作（spike 版）：生成单步 script + 步级字段级改写循环。

对齐：UserWorkflow 4 修订工作流——M1 步级字段级修改（narration/visual_hint/duration），
走 Revision Proposal 流；全文重写为 M3。

spike 简化：LLM 可用时生成 narration，否则用模板 fallback（保证闭环可跑通）。
"""

import json
import sys
from pathlib import Path

from spike_m1.core.artifacts import ArtifactStore

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

INTENTS = ["explain", "compare", "show_impl", "show_relation", "show_evolution", "recap"]


def _llm() -> object | None:
    if __import__("os").environ.get("SPIKE_NO_LLM"):
        return None  # 确定性优先：spike 跑模板，不依赖 LLM 质量波动
    try:
        from src.llm.llm import LLMProvider
        from src.config import load_config
        cfg = load_config()
        provider = cfg.get("provider", "anthropic")
        if provider == "ollama":
            return None  # spike 不跑本地模型，走模板
        return LLMProvider(
            api_key=cfg.get("api_key", ""),
            model=cfg.get("model", "claude-sonnet-4-6"),
            base_url=cfg.get("base_url", ""),
            api_format="openai" if provider == "agent_sdk" else "anthropic",
        )
    except Exception:
        return None


def _fallback_narration(title: str, intent: str) -> str:
    tpl = {
        "explain": "这个概念我们用一个例子讲清楚：{title}。记住，理解它只需要抓住两个要点。",
        "show_impl": "直接看实现。这里的关键一行是 {title} 的配置入口——改一处，全链路生效。",
        "recap": "总结一下：第一，理解了 {title} 的核心；第二，知道了怎么用；第三，下一步是动手试。",
    }
    return tpl.get(intent, f"我们来看 {title} 在这个场景下怎么用。")


def write_script(title: str, store: ArtifactStore, step_id: str = "n_001",
                 intent: str = "explain", narration_override: str | None = None) -> dict:
    """生成单步脚本（v1：material → script，依赖边带版本）。"""
    if intent not in INTENTS:
        raise ValueError(f"intent 必须是 6 词封闭表之一: {INTENTS}")

    narration = narration_override
    if narration is None:
        llm = _llm()
        if llm is not None:
            try:
                sys_prompt = ("你是技术讲解脚本作者。只输出口播文案本体（一段话），"
                              "不超过 80 字，口语化，禁止书面语。")
                user_prompt = (f"素材标题《{title}》，步骤目的 intent={intent}，"
                               f"写这一步的口播文案。")
                narration = llm.chat(messages=[{"role": "user", "content": user_prompt}],
                                     system=sys_prompt, max_tokens=300).strip()
            except Exception:
                narration = None
        if not narration:
            narration = _fallback_narration(title, intent)

    step = {
        "id": step_id,
        "purpose": {"intent": intent, "key_message": f"{title} 的核心用法"},
        "narration": narration,
        "duration_sec": 8,
        "visual_hint": "概念卡片 + 关键行高亮",
    }
    mat = store.read("material")
    version = store.write("script", {"title": title, "steps": [step]},
                          generated_from=[{"artifact": "material",
                                           "version": mat["version"] if mat else 0}])
    return {"ok": True, "version": version, "step": step}


def revise_step(store: ArtifactStore, step_id: str, field: str, value) -> dict:
    """步级字段级改写（M1）：仅重生成该步，下游 stale 由依赖版本差计算。

    field ∈ {narration, visual_hint, duration_sec}
    """
    if field not in {"narration", "visual_hint", "duration_sec"}:
        raise ValueError("M1 只支持字段级修改: narration / visual_hint / duration_sec")

    cur = store.read("script")
    if not cur:
        raise RuntimeError("script 不存在")
    steps = [dict(s) for s in cur["content"]["steps"]]
    for s in steps:
        if s["id"] == step_id:
            if field == "duration_sec":
                s[field] = int(value)
            else:
                s[field] = str(value)
            break
    else:
        raise KeyError(f"step 不存在: {step_id}")

    version = store.write("script", {"title": cur["content"]["title"], "steps": steps},
                          generated_from=cur["generated_from"])
    return {"ok": True, "version": version, "step_id": step_id,
            "changed_field": field, "impact": ["scene", "preview"]}
