"""Content Enricher — scene plan + info_pool → visual device declarations v2.

LLM 输出设备声明 (JSON) 而非 HTML 字符串。
确定性渲染引擎将设备声明转为 HTML。

生成策略：每章一个批量 LLM 请求——LLM 可见整章上下文，
设备轮换与视觉节奏可整体设计（替代旧的每步独立 100 并发请求）。
生成后由内容审查 gate 质检，不合格步骤带反馈重生成一轮。
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from collections import Counter
from src.llm.factory import create_batch_provider
from src.models.scene import ScenePlan
from src.models.outline import Outline
from src.utils.file_io import read_text, read_json, write_json
from src.utils.json_parser import parse_json
from src.utils.prompt_loader import load_prompt
from src.modules.device_renderer import render_all
from src.modules.preset_registry import render_direction

SYSTEM_PROMPT = load_prompt("enricher.md")
MAX_WORKERS = 8
SOURCE_EXCERPT_LEN = 4000


def enrich_scenes(scene_plan_path, workspace_dir, provider=None, max_retries=2,
                  callbacks=None, max_workers=MAX_WORKERS, review=True,
                  preset: dict | None = None):
    """为 scene plan 的每个 step 生成视觉设备声明，由引擎渲染为 HTML。

    preset: 创作方向预设快照（A-010 Phase 2.3，C-039 消费映射）——
    visual_direction(color_system + illustration_style + typography) 注入
    每章 prompt 的"视觉方向"块。

    返回 enriched_scenes.json 的路径。
    """
    cb = callbacks
    if provider is None:
        provider = create_batch_provider()

    ws = Path(workspace_dir)
    scene = ScenePlan(**read_json(scene_plan_path))

    nar_map = _load_narration(ws)
    info_pool_map, chapter_title_map = _load_outline(ws)
    source_text = _load_source(ws)

    chapter_ctxs = _build_chapter_contexts(
        scene, nar_map, info_pool_map, chapter_title_map, source_text)
    if preset:
        direction = render_direction(preset, "enrich")
        for ctx in chapter_ctxs:
            ctx["visual_direction"] = direction
    results, order = _batch_generate(
        chapter_ctxs, provider, max_retries, max_workers, cb)

    title_map = {s["step_id"]: s["title"]
                 for ctx in chapter_ctxs for s in ctx["steps"]}
    for sid, step in results.items():
        step["title"] = title_map.get(sid, "")
        if "data" in step:
            step["data"] = _sanitize_data(step["data"])

    enriched_steps = [results[sid] for sid in order]

    # 拦截指令语 headline：LLM 可能把 visual_goal / purpose 原文当作标题输出
    enriched_steps = _sanitize_headlines(enriched_steps, scene, nar_map)

    # 内容审查 gate：质检 + 带反馈重生成
    if review:
        enriched_steps = _content_review_loop(
            enriched_steps, chapter_ctxs, provider, cb)
        enriched_steps = _sanitize_headlines(enriched_steps, scene, nar_map)

    # 引擎渲染：将设备声明转为 HTML
    enriched_steps = render_all(enriched_steps)

    enriched_path = ws / "scenes" / "enriched_scenes.json"
    enriched_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(str(enriched_path), {"steps": enriched_steps})

    _print_quality_report(enriched_steps, scene)

    return str(enriched_path)


# ── 上下文加载 ──────────────────────────────────────────────────────────────

def _load_narration(ws: Path) -> dict:
    """script.json → {narration_id: text}。"""
    nar_map = {}
    script_path = ws / "planning" / "script.json"
    if script_path.exists():
        try:
            from src.models.script import Script
            script = Script(**read_json(str(script_path)))
            for sec in script.sections:
                for n in sec.narration:
                    nar_map[n.id] = n.text
        except Exception:
            pass
    return nar_map


def _load_outline(ws: Path):
    """outline.json → (info_pool_map, chapter_title_map)。"""
    info_pool_map = {}
    chapter_title_map = {}
    outline_path = ws / "planning" / "outline.json"
    if outline_path.exists():
        try:
            outline = Outline(**read_json(str(outline_path)))
            for ch in outline.chapters:
                info_pool_map[ch.chapter_id] = ch.info_pool
                chapter_title_map[ch.chapter_id] = ch.title
        except Exception:
            pass
    return info_pool_map, chapter_title_map


def _load_source(ws: Path) -> str:
    source_path = ws / "source" / "source.md"
    if source_path.exists():
        try:
            return read_text(str(source_path))[:SOURCE_EXCERPT_LEN]
        except Exception:
            pass
    return ""


# ── 章节级批量生成 ──────────────────────────────────────────────────────────

def _build_chapter_contexts(scene, nar_map, info_pool_map,
                            chapter_title_map, source_text) -> list:
    """为每章组装批量生成所需的上下文。"""
    contexts = []
    for ch in scene.chapters:
        pool = info_pool_map.get(ch.chapter_id, [])
        pool_str = "\n".join(f"- {p}" for p in pool) if pool else "(none)"
        steps_meta = []
        for step in ch.steps:
            nar_text = nar_map.get(step.narration_ref, step.title)
            extra = ""
            hook = getattr(step, "hook", "") or ""
            payoff = getattr(step, "payoff", "") or ""
            visual_goal = getattr(step, "visual_goal", "") or ""
            if hook:
                extra += f"\n钩子信息: {hook}"
            if payoff:
                extra += f"\nPayoff: {payoff}"
            if visual_goal:
                extra += f"\n视觉目标: {visual_goal}"
            steps_meta.append({
                "step_id": step.step_id,
                "title": step.title,
                "type": step.type,
                "narration": nar_text,
                "extra": extra,
            })
        contexts.append({
            "chapter_id": ch.chapter_id,
            "title": chapter_title_map.get(ch.chapter_id, ""),
            "step_ids": [s["step_id"] for s in steps_meta],
            "steps": steps_meta,
            "pool_str": pool_str,
            "source_excerpt": source_text[:SOURCE_EXCERPT_LEN],
        })
    return contexts


def _build_chapter_prompt(ctx, only_steps=None, feedback=""):
    """组装整章批量 prompt；only_steps 指定时只输出单步（重生成用）。"""
    steps = [s for s in ctx["steps"]
             if only_steps is None or s["step_id"] in only_steps]
    blocks = []
    for s in steps:
        blocks.append(
            f"--- Step {s['step_id']} ---\n"
            f"类型提示: {s['type']}\n"
            f"标题: {s['title']}\n"
            f"旁白: {s['narration']}"
            f"{s['extra']}"
        )
    instruction = (
        "输出 JSON 数组，覆盖全部列出的 step_id（缺步会按 statement 兜底）。"
        if len(steps) > 1
        else "输出 JSON 数组，仅包含该步一个对象。"
    )
    direction = ctx.get("visual_direction", "")
    direction_block = f"\n{direction}\n" if direction else ""
    return (
        f"章节: {ctx['title']} ({ctx['chapter_id']})\n\n"
        f"Info Pool（真实数据来源，图表数据必须取自此处）:\n{ctx['pool_str']}\n\n"
        f"{direction_block}"
        f"步骤:\n{chr(10).join(blocks)}\n\n"
        f"原文片段（供取数参考）:\n{ctx['source_excerpt']}\n\n"
        f"{instruction}\n"
        f"设备序列请整体设计：相邻步骤轮换设备类型，避免连续 3 步相同。"
        f"{feedback}"
    )


def _batch_generate(chapter_ctxs, provider, max_retries, max_workers, cb):
    """每章一个 LLM 请求批量生成。

    返回 ({step_id: 设备声明}, 全局 step_id 顺序)。
    """
    order = [sid for ctx in chapter_ctxs for sid in ctx["step_ids"]]
    results = {}
    if not chapter_ctxs:
        return results, order

    total = len(chapter_ctxs)
    done = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(_enrich_chapter, ctx, provider, max_retries): ctx
            for ctx in chapter_ctxs
        }
        for f in as_completed(futures):
            ctx = futures[f]
            try:
                ch_results = f.result()
            except Exception:
                ch_results = {}
            for sid in ctx["step_ids"]:
                results[sid] = ch_results.get(sid) or _fallback_step(sid, {})
            done += 1
            if cb:
                cb.on_log("info", f"Enriching chapters: {done}/{total}")
            elif done % 3 == 0:
                print(f"  Enriching chapters: {done}/{total}")
    return results, order


def _enrich_chapter(ctx, provider, max_retries):
    """单章批量生成。返回 {step_id: {device, data}}。"""
    from src.utils.json_parser import is_truncated

    user = _build_chapter_prompt(ctx)
    for attempt in range(max_retries):
        try:
            resp = provider.chat(
                messages=[{"role": "user", "content": user}],
                system=SYSTEM_PROMPT,
                max_tokens=16384,
            )
            if is_truncated(resp):
                user = _build_chapter_prompt(
                    ctx,
                    feedback="\n\n上一轮输出被截断（JSON 未闭合）。"
                             "请精简 data 字段内容，确保输出完整闭合。",
                )
                continue
            items = _extract_device_list(parse_json(resp))
            if items:
                return {it["step_id"]: it for it in items if it["step_id"]}
        except Exception:
            if attempt == max_retries - 1:
                break
    return {}


def _extract_device_list(parsed) -> list:
    """从 LLM 响应中提取设备声明数组（兼容单对象/数组/含 steps 键的对象）。"""
    if isinstance(parsed, dict):
        if "device" in parsed and "data" in parsed:
            parsed = [parsed]
        elif isinstance(parsed.get("steps"), list):
            parsed = parsed["steps"]
        else:
            return []
    if not isinstance(parsed, list):
        return []
    out = []
    for item in parsed:
        if isinstance(item, dict) and "device" in item and "data" in item:
            out.append({
                "step_id": item.get("step_id", ""),
                "device": item["device"],
                "data": item["data"],
            })
    return out


def _fallback_step(step_id: str, task: dict) -> dict:
    """降级：设备生成失败时，用 statement + 原标题做兜底。"""
    title = task.get("title", step_id) if isinstance(task, dict) else step_id
    return {
        "step_id": step_id,
        "title": title,
        "device": "statement",
        "data": {"headline": title},
    }


# ── 内容审查 gate ───────────────────────────────────────────────────────────

def _content_review_loop(steps, chapter_ctxs, provider, cb):
    """LLM 质检设备声明，不合格步骤带反馈重生成一轮。保持原始顺序。

    每步写入 review 元数据（供 GUI 呈现）：
      {"status": "passed|flagged|fixed", "reason": "..."}
    """
    from src.modules.validation.content_review import review_chapter

    step_map = {s["step_id"]: s for s in steps}
    for s in steps:
        s["review"] = {"status": "passed", "reason": ""}

    fixed_total = 0
    for ctx in chapter_ctxs:
        ch_steps = [step_map[sid] for sid in ctx["step_ids"] if sid in step_map]
        issues = review_chapter(ctx, ch_steps, provider)
        if not issues:
            continue
        print(f"  Review {ctx['chapter_id']}: {len(issues)} issue(s)")
        for issue in issues:
            sid = issue["step_id"]
            if sid not in step_map:
                continue
            reason = issue.get("reason", "")
            step_map[sid]["review"] = {"status": "flagged", "reason": reason}
            fixed = _regenerate_step(ctx, sid, reason, provider)
            if fixed:
                fixed["data"] = _sanitize_data(fixed.get("data", {}))
                fixed["review"] = {"status": "fixed", "reason": reason}
                step_map[sid] = fixed
                fixed_total += 1
                if cb:
                    cb.on_log("info", f"Review fixed: {sid}")
    if cb:
        cb.on_log("info", f"Content review: {fixed_total} steps regenerated")
    elif fixed_total:
        print(f"  Review: {fixed_total} steps regenerated")
    return [step_map[s["step_id"]] for s in steps]


# ── GUI 单步操作 API ────────────────────────────────────────────────────────

def regenerate_step(scene_plan_path, workspace_dir, step_id, reason="",
                    provider=None):
    """GUI 用：对单个步骤重新生成设备声明，更新 enriched_scenes.json。

    返回更新后的步骤 dict（含 html），失败返回 None。
    """
    if provider is None:
        provider = create_batch_provider()

    ws = Path(workspace_dir)
    scene = ScenePlan(**read_json(scene_plan_path))
    nar_map = _load_narration(ws)
    info_pool_map, chapter_title_map = _load_outline(ws)
    source_text = _load_source(ws)
    ctxs = _build_chapter_contexts(
        scene, nar_map, info_pool_map, chapter_title_map, source_text)
    ctx = next((c for c in ctxs if step_id in c["step_ids"]), None)
    if ctx is None:
        return None

    fixed = _regenerate_step(ctx, step_id, reason or "用户手动重新生成", provider)
    if fixed is None:
        return None
    fixed["data"] = _sanitize_data(fixed.get("data", {}))

    # 指令语 headline 拦截（单步版）
    from src.utils.instruction_guard import looks_like_instruction
    ref_map = {s.step_id: s.narration_ref
               for ch in scene.chapters for s in ch.steps}
    if looks_like_instruction(fixed.get("data", {}).get("headline", "")):
        fallback = _audience_fallback(fixed, ref_map, nar_map)
        if fallback:
            fixed["data"]["headline"] = fallback

    fixed["html"] = render_all([fixed])[0]["html"]
    _update_enriched_step(ws, fixed)
    return fixed


def mark_step_passed(workspace_dir, step_id, reason="用户人工确认"):
    """GUI 用：把某步 review 状态改为 passed（用户人工批准）。"""
    ws = Path(workspace_dir)
    enr_path = ws / "scenes" / "enriched_scenes.json"
    if not enr_path.exists():
        return False
    data = read_json(str(enr_path))
    for s in data.get("steps", []):
        if s.get("step_id") == step_id:
            s["review"] = {"status": "passed", "reason": reason}
            write_json(str(enr_path), data)
            return True
    return False


def update_step_declaration(workspace_dir, step_id, device, data, title=""):
    """GUI/CLI 用：手动修改单步设备声明，重渲染并写回 enriched_scenes.json。

    device/data 经设备模型 pydantic 校验，失败抛 ValueError。
    返回更新后的步骤 dict。
    """
    from src.modules.device_renderer import render_device
    from src.models.visual_device import DEVICE_REGISTRY

    if not isinstance(data, dict):
        raise ValueError("data 必须是 JSON 对象")
    model_cls = DEVICE_REGISTRY.get(device)
    if model_cls is None:
        raise ValueError(f"未知设备类型: {device}")
    model_cls(**data)  # pydantic 校验，失败抛异常

    ws = Path(workspace_dir)
    enr_path = ws / "scenes" / "enriched_scenes.json"
    if not enr_path.exists():
        return None
    html = render_device(device, data, title)
    step = {
        "step_id": step_id,
        "title": title,
        "device": device,
        "data": data,
        "html": html,
        "review": {"status": "passed", "reason": "用户手动编辑"},
    }
    _update_enriched_step(ws, step)
    return step


def load_review_status(workspace_dir):
    """读取 enriched_scenes.json 的审查状态。返回 [{step_id, device, review}]。"""
    ws = Path(workspace_dir)
    enr_path = ws / "scenes" / "enriched_scenes.json"
    if not enr_path.exists():
        return []
    data = read_json(str(enr_path))
    return [{
        "step_id": s.get("step_id", ""),
        "device": s.get("device", ""),
        "review": s.get("review", {}),
    } for s in data.get("steps", [])]


def _update_enriched_step(ws: Path, step_dict: dict):
    """把单步更新写回 enriched_scenes.json（已存在则替换）。"""
    enr_path = ws / "scenes" / "enriched_scenes.json"
    if not enr_path.exists():
        return
    data = read_json(str(enr_path))
    steps = data.get("steps", [])
    for i, s in enumerate(steps):
        if s.get("step_id") == step_dict.get("step_id"):
            steps[i] = step_dict
            break
    else:
        steps.append(step_dict)
    write_json(str(enr_path), {"steps": steps})


def _regenerate_step(ctx, sid, reason, provider, max_retries=2):
    """带质检反馈的单步重生成。返回新设备声明或 None。"""
    from src.utils.json_parser import is_truncated

    step_meta = next((s for s in ctx["steps"] if s["step_id"] == sid), None)
    if not step_meta:
        return None
    user = _build_chapter_prompt(
        ctx,
        only_steps=[sid],
        feedback=f"\n\n上一轮质检未通过: {reason}\n请修正后重新输出该步。",
    )
    for attempt in range(max_retries):
        try:
            resp = provider.chat(
                messages=[{"role": "user", "content": user}],
                system=SYSTEM_PROMPT,
                max_tokens=8192,
            )
            if is_truncated(resp):
                continue
            for item in _extract_device_list(parse_json(resp)):
                if item["step_id"] == sid:
                    item["title"] = step_meta["title"]
                    return item
        except Exception:
            if attempt == max_retries - 1:
                break
    return None


# ── 指令语 headline 拦截 ────────────────────────────────────────────────────

def _sanitize_headlines(steps: list, scene, nar_map: dict) -> list:
    """拦截指令语 headline：LLM 把 visual_goal/purpose 原文当标题输出时，
    回退到 narration 首句，防止"给 LLM 看的指令"出现在观众画面上。"""
    from src.utils.instruction_guard import looks_like_instruction

    ref_map = {}
    for ch in scene.chapters:
        for step in ch.steps:
            ref_map[step.step_id] = step.narration_ref

    fixed = 0
    for step in steps:
        data = step.get("data", {})
        headline = data.get("headline", "")
        if not looks_like_instruction(headline):
            continue
        fallback = _audience_fallback(step, ref_map, nar_map)
        if fallback:
            data["headline"] = fallback
            fixed += 1
    if fixed:
        print(f"  Headline guard: {fixed} instruction-style headlines replaced")
    return steps


def _audience_fallback(step: dict, ref_map: dict, nar_map: dict) -> str:
    """为指令语 headline 构造面向观众的兜底标题。

    优先级：narration 首句 → step title → 空。
    """
    import re
    from src.utils.instruction_guard import looks_like_instruction

    sid = step.get("step_id", "")
    nar_id = ref_map.get(sid, "")
    if nar_id and nar_map.get(nar_id):
        text = nar_map[nar_id].strip()
        first = re.split(r"[。！？!?]", text)[0].strip()
        if first:
            return first[:60]
    title = step.get("title", "").strip()
    if title and not looks_like_instruction(title):
        return title[:60]
    return ""


# ── 数据清洗与质量报告 ──────────────────────────────────────────────────────

def _sanitize_data(data: dict) -> dict:
    """清洗设备数据：移除 Markdown 语法和 URL。"""
    import re
    clean = {}
    for k, v in data.items():
        if isinstance(v, str):
            v = re.sub(r'\[([^\]]*)\]\([^)]+\)', r'\1', v)  # [text](url) → text
            v = re.sub(r'\*\*([^*]+)\*\*', r'\1', v)         # **bold** → bold
            v = re.sub(r'__([^_]+)__', r'\1', v)             # __bold__ → bold
            v = re.sub(r'`([^`]+)`', r'\1', v)               # `code` → code
            v = re.sub(r'#{2,}\s*', '', v)                   # ## heading → heading
            v = re.sub(r'https?://\S+', '', v)               # bare URLs → removed
            v = v.strip()
        elif isinstance(v, list):
            v = [_sanitize_data({"i": i})["i"] if isinstance(i, dict) else i for i in v]
        elif isinstance(v, dict):
            v = _sanitize_data(v)
        clean[k] = v
    return clean


def _print_quality_report(steps: list, scene: ScenePlan):
    """打印设备多样性和质量报告。"""
    device_counts = Counter(s.get("device", "statement") for s in steps)
    rich = sum(1 for s in steps if s.get("device", "statement") != "statement")
    fallback = sum(1 for s in steps
                   if s.get("device") == "statement"
                   and len(s.get("data", {}).get("headline", "")) < 10)

    print(f"  Enriched: {len(steps)} steps ({rich} rich, {fallback} fallback)")
    devices = " ".join(f"{k}({v})" for k, v in device_counts.most_common())
    print(f"  Devices: {devices}")

    # 设备单调检测
    for ch in scene.chapters:
        ch_steps = [s for s in steps if s["step_id"].startswith(ch.chapter_id)]
        if len(ch_steps) <= 4:
            continue
        ch_counts = Counter(s.get("device", "") for s in ch_steps)
        dominant = ch_counts.most_common(1)[0]
        if dominant[1] / len(ch_steps) > 0.5:
            print(f"  ⚠ {ch.chapter_id}: {dominant[0]} 占 "
                  f"{dominant[1]}/{len(ch_steps)}（单调风险）")

    # 反单调检测
    device_seq = [s.get("device", "") for s in steps]
    run = 1
    for i in range(1, len(device_seq)):
        if device_seq[i] == device_seq[i - 1]:
            run += 1
            if run == 3:
                sid = steps[i]["step_id"]
                print(f"  ⚠ {sid}: 连续 {run} 步使用 {device_seq[i]}（反单调违规）")
        else:
            run = 1
