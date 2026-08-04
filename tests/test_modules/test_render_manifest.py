"""Render Manifest Builder/Validator 测试 — M4-01（C-041）。

验收锚点：manifest 是渲染计划（引用 + 声明，不复制 Artifact）；
builder 确定性（同输入同输出）；validator 引用完整性校验。
"""

import json

import pytest

from src.models.creative_preset import CreativePreset
from src.modules.render_manifest import (build_confirmed_manifest,
                                         build_preview_manifest, load_manifest,
                                         validate_manifest)
from src.modules.storyboard_compiler.compiler import preset_theme


def _write_plan(tmp_path, theme="gentleman", steps=("ch_01_s01", "ch_01_s02")):
    chapters = [{
        "chapter_id": "ch_01",
        "theme": theme,
        "steps": [{
            "step_id": sid, "type": "text", "title": f"步 {i}",
            "narration_ref": f"n_00{i}",
        } for i, sid in enumerate(steps, start=1)],
    }]
    plan = {"scene_plan_id": "权限模式", "chapters": chapters}
    p = tmp_path / "scenes" / "scene_plan.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return p


def _write_script(tmp_path):
    script = {"script_id": "权限模式", "sections": [{
        "section_id": "ch_01", "title": "章节一",
        "narration": [{"id": "n_001", "text": "六种模式。",
                       "target_seconds": 8}]}]}
    p = tmp_path / "planning" / "script.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")


def _write_outline(tmp_path):
    outline = {"outline_id": "权限模式", "chapters": [{
        "chapter_id": "ch_01", "title": "章节一", "steps": [], "info_pool": []}]}
    p = tmp_path / "planning" / "outline.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")


def _preset(preset_id="technical_explainer"):
    from src.modules.preset_registry import PresetRegistry
    return PresetRegistry().get(preset_id)


# ── Builder ───────────────────────────────────────────────────────────

def test_builder_manifest_shape(tmp_path):
    """builder 产物：source_context 溯源 + scene 级 visual_direction 声明。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    path = build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset())
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    assert data["manifest_version"] == "1.0"
    assert data["project_id"] == "权限模式"
    assert data["source_context"] == {"preset_id": "technical_explainer",
                                      "preset_version": 1}
    ch = data["chapters"][0]
    assert ch["chapter_id"] == "ch_01"
    assert ch["title"] == "章节一"  # outline 标题
    assert ch["narration_ref"] == "script/ch_01"
    assert ch["theme"] == "gentleman"
    assert [r["scene_id"] for r in ch["scene_refs"]] == ["ch_01_s01", "ch_01_s02"]
    vd = ch["scene_refs"][0]["visual_direction"]
    assert vd["layout"] == "split" and vd["typography"] == "mono"
    assert vd["illustration_style"] == "diagram"
    assert ch["render_defaults"]["subtitle_style"] == "bottom"
    assert ch["render_defaults"]["transition_style"] == "fade"
    assert path == str(tmp_path / "renders" / "manifest.json")


def test_builder_accepts_dict_preset(tmp_path):
    """preset 传 dict 也可（API 薄壳透传场景）。"""
    _write_plan(tmp_path)
    path = build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset().model_dump())
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    assert data["source_context"]["preset_id"] == "technical_explainer"


def test_builder_theme_fallback_via_preset(tmp_path):
    """scene_plan 无 theme → preset_theme 派生（A-010 消费映射复用）。"""
    _write_plan(tmp_path, theme="")
    path = build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset())
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    assert data["chapters"][0]["theme"] == preset_theme(_preset().model_dump())


def test_builder_documentary_preset_declaration(tmp_path):
    """documentary_story → fullscreen/serif/abstract 声明（验收锚点）。"""
    _write_plan(tmp_path, theme="dark-tech")
    build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                          str(tmp_path), _preset("documentary_story"))
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    vd = data["chapters"][0]["scene_refs"][0]["visual_direction"]
    assert vd["layout"] == "fullscreen" and vd["typography"] == "serif"
    assert vd["illustration_style"] == "abstract"
    assert data["chapters"][0]["render_defaults"]["subtitle_style"] == "highlighted"


def test_builder_deterministic(tmp_path):
    """同输入两次构建 → 字节级一致（渲染计划确定性）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    plan_path = str(tmp_path / "scenes" / "scene_plan.json")
    build_preview_manifest(plan_path, str(tmp_path), _preset())
    first = (tmp_path / "renders" / "manifest.json").read_text("utf-8")
    build_preview_manifest(plan_path, str(tmp_path), _preset())
    second = (tmp_path / "renders" / "manifest.json").read_text("utf-8")
    assert first == second


# ── Validator ─────────────────────────────────────────────────────────

def _manifest_path(tmp_path):
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                          str(tmp_path), _preset())
    return tmp_path / "renders" / "manifest.json"


def test_validator_pass(tmp_path):
    manifest = load_manifest(str(_manifest_path(tmp_path)))
    findings = validate_manifest(manifest,
                                 str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path))
    assert findings == []


def test_validator_missing_scene_ref(tmp_path):
    _write_plan(tmp_path)
    path = _manifest_path(tmp_path)
    data = json.loads(path.read_text("utf-8"))
    data["chapters"][0]["scene_refs"].pop()
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    manifest = load_manifest(str(path))
    findings = validate_manifest(manifest,
                                 str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path))
    assert any(f["rule"] == "scene_ref" for f in findings)


def test_validator_unknown_theme(tmp_path):
    path = _manifest_path(tmp_path)
    data = json.loads(path.read_text("utf-8"))
    data["chapters"][0]["theme"] = "neon-punk"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    manifest = load_manifest(str(path))
    findings = validate_manifest(manifest,
                                 str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path))
    assert any(f["rule"] == "theme" and "neon-punk" in f["message"]
               for f in findings)


def test_validator_dangling_narration_ref(tmp_path):
    path = _manifest_path(tmp_path)
    data = json.loads(path.read_text("utf-8"))
    data["chapters"][0]["narration_ref"] = "script/ghost"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    manifest = load_manifest(str(path))
    findings = validate_manifest(manifest,
                                 str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path))
    assert any(f["rule"] == "narration_ref" for f in findings)


def test_validator_unknown_preset(tmp_path):
    path = _manifest_path(tmp_path)
    data = json.loads(path.read_text("utf-8"))
    data["source_context"]["preset_id"] = "ghost_preset"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    manifest = load_manifest(str(path))
    findings = validate_manifest(manifest,
                                 str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path))
    assert any(f["rule"] == "source_context" for f in findings)


def test_load_manifest_rejects_invalid(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text('{"manifest_version": "1.0"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_manifest(str(p))


def test_load_manifest_missing_file(tmp_path):
    with pytest.raises(ValueError):
        load_manifest(str(tmp_path / "nope.json"))


# ── Chapter Renderer 消费（M4-01 验收锚点：preset 非装饰字段）──

def _render_ws(tmp_path, plan_theme=""):
    """带 vendor + 三产物的 workspace；plan_theme 空 → theme 由 preset 派生。"""
    from src.utils.vendor import VENDOR_FILES, vendor_dir
    vd = vendor_dir(str(tmp_path))
    vd.mkdir(parents=True, exist_ok=True)
    for name in VENDOR_FILES:
        (vd / name).write_bytes(b"x" * 2000)
    _write_plan(tmp_path, theme=plan_theme)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    return tmp_path


def _render(ws, preset_id, plan_theme=""):
    from src.modules.chapter_generator.generator import generate_chapters
    plan_path = str(ws / "scenes" / "scene_plan.json")
    mpath = build_preview_manifest(plan_path, str(ws), _preset(preset_id))
    generate_chapters(plan_path, str(ws), theme="dark-tech",
                      render_manifest_path=mpath,
                      output_dir=str(ws / "renders"))
    return (ws / "renders" / "ch_01" / "index.html").read_text("utf-8")


def test_render_technical_explainer_consumes_manifest(tmp_path):
    """technical_explainer → theme=gentleman + font=mono + diagram 零注入。"""
    ws = _render_ws(tmp_path)
    html = _render(ws, "technical_explainer")
    assert "Cascadia Code" in html  # typography=mono 消费
    assert "Georgia" not in html
    meta = json.loads((ws / "renders" / "ch_01" / "render_meta.json")
                      .read_text("utf-8"))
    assert meta["theme"] == "gentleman"  # split+subtle → gentleman
    assert meta["visual_direction"]["typography"] == "mono"
    assert meta["visual_direction"]["illustration_style"] == "diagram"
    assert meta["render_defaults"]["transition_style"] == "fade"


def test_render_documentary_differs_visually(tmp_path):
    """documentary_story → theme=dark-tech + font=serif + abstract 注入。
    与 technical_explainer 输出差异肉眼可辨（验收）。"""
    ws = _render_ws(tmp_path)
    html = _render(ws, "documentary_story")
    assert "Georgia" in html  # typography=serif 消费
    assert "radial-gradient(ellipse 55% 40% at 18% 28%" in html  # abstract 注入
    meta = json.loads((ws / "renders" / "ch_01" / "render_meta.json")
                      .read_text("utf-8"))
    assert meta["theme"] == "dark-tech"  # fullscreen+static → dark-tech
    assert meta["visual_direction"]["illustration_style"] == "abstract"
    assert meta["render_defaults"]["subtitle_style"] == "highlighted"


def test_render_preset_diff_not_decoration(tmp_path):
    """验收锚点：两种 preset 的 HTML 字节级不同（决策真的改变产物）。"""
    ws1 = _render_ws(tmp_path / "a")
    ws2 = _render_ws(tmp_path / "b")
    html_tech = _render(ws1, "technical_explainer")
    html_doc = _render(ws2, "documentary_story")
    assert html_tech != html_doc
    assert "--bg" in html_tech and "--bg" in html_doc  # 同模板结构


def test_render_without_manifest_backward_compatible(tmp_path):
    """无 manifest → 输出 chapters/、theme 参数生效、无 render_meta。"""
    from src.modules.chapter_generator.generator import generate_chapters
    ws = _render_ws(tmp_path)
    plan_path = str(ws / "scenes" / "scene_plan.json")
    generate_chapters(plan_path, str(ws), theme="dark-tech")
    assert (ws / "chapters" / "ch_01" / "index.html").exists()
    assert not (ws / "chapters" / "ch_01" / "render_meta.json").exists()
    assert not (ws / "renders").exists()


def test_render_manifest_theme_priority(tmp_path):
    """manifest 声明 theme 优先于 theme 参数（渲染唯一输入）。"""
    from src.modules.chapter_generator.generator import generate_chapters
    ws = _render_ws(tmp_path)
    plan_path = str(ws / "scenes" / "scene_plan.json")
    build_preview_manifest(plan_path, str(ws), _preset())
    data = json.loads((ws / "renders" / "manifest.json").read_text("utf-8"))
    data["chapters"][0]["theme"] = "dark-tech"
    (ws / "renders" / "manifest.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8")
    generate_chapters(plan_path, str(ws), theme="gentleman",
                      render_manifest_path=str(ws / "renders" / "manifest.json"),
                      output_dir=str(ws / "renders"))
    html = (ws / "renders" / "ch_01" / "index.html").read_text("utf-8")
    assert "--bg: #0d1117" in html  # dark-tech 背景（manifest 声明生效）


# ── Manifest Gate（M4-02，C-042）：confirmed 模式 ─────────────────────────

def _accept_all_scenes(tmp_path, step_ids=("ch_01_s01", "ch_01_s02")):
    """预置全部 step 的 confirmed scene 资产 + 全部章节 audio + timeline
    （M4-02/03/04 三重 gate 输入）。"""
    from src.core.artifacts import ArtifactStore
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.proposal import ProposalService
    from src.services.scene_plan import apply_scene
    store = ArtifactStore(str(tmp_path))
    for sid in step_ids:
        r = propose_scene_from_plan(store, sid, preset=_preset())
        svc = ProposalService(str(store.root))
        svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                    "target": {"artifact_id": "scene", "step_id": sid},
                    "change_summary": "handoff", "impact_set": [],
                    "payload": r["payload"], "decision_origin": "system_default"})
        apply_scene(store, r["payload"]["scene"], r["proposal_id"])
        svc.transition(r["proposal_id"], "accepted")
    from src.modules.audio_runtime import MockProvider, run_audio
    run_audio(str(tmp_path), provider=MockProvider(), preset=_preset())
    plan = json.loads((tmp_path / "scenes" / "scene_plan.json")
                      .read_text("utf-8"))
    all_ids = {s["step_id"] for ch in plan["chapters"] for s in ch["steps"]}
    if set(step_ids) == all_ids:  # 部分 accept 场景：timeline 组装会被 scene gate 拦
        from src.modules.timeline_assembly import assemble_timeline
        assemble_timeline(str(tmp_path), store=store)
    return store


def test_confirmed_manifest_rejects_unconfirmed(tmp_path):
    """验收 1：未 accept scene → build_confirmed_manifest reject（列出缺失）。"""
    _write_plan(tmp_path)
    with pytest.raises(ValueError, match="ch_01_s01"):
        build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset())
    assert not (tmp_path / "renders" / "manifest.json").exists()  # 不产计划


def test_confirmed_manifest_generated_after_accept(tmp_path):
    """验收 2：accept 后 → scene 资产存在 → manifest generated（消费资产）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    store = _accept_all_scenes(tmp_path)
    path = build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                    str(tmp_path), _preset(), store=store)
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    ref = data["chapters"][0]["scene_refs"][0]
    assert ref["scene_id"] == "ch_01_s01"
    assert ref["scene_type"] == "statement"  # 从资产取（非 scene_plan type）
    assert ref["scene_artifact_version"] == 1
    ch = data["chapters"][0]
    assert ch["audio_ref"].startswith("audio/artifacts/")  # M4-03 音频接线
    assert ch["narration_ref"] == "script/ch_01"  # script 来源不覆盖
    # manifest 注册 ArtifactStore（C-036 锚点：scene 版本 + timeline 版本）
    doc = store.read("render_manifest")
    assert doc["generated_from"] == [
        {"artifact": "scene_ch_01_s01", "version": 1},
        {"artifact": "scene_ch_01_s02", "version": 1},
        {"artifact": "timeline", "version": 1}]
    assert path == str(tmp_path / "renders" / "manifest.json")


def test_confirmed_manifest_rejects_missing_audio(tmp_path):
    """验收 3（M4-03）：scene 全确认但无 audio → reject（Render 输入不完整）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    from src.core.artifacts import ArtifactStore
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.proposal import ProposalService
    from src.services.scene_plan import apply_scene
    store = ArtifactStore(str(tmp_path))
    for sid in ("ch_01_s01", "ch_01_s02"):
        r = propose_scene_from_plan(store, sid, preset=_preset())
        svc = ProposalService(str(store.root))
        svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                    "target": {"artifact_id": "scene", "step_id": sid},
                    "change_summary": "x", "impact_set": [],
                    "payload": r["payload"], "decision_origin": "system_default"})
        apply_scene(store, r["payload"]["scene"], r["proposal_id"])
    with pytest.raises(ValueError, match="缺失音频"):
        build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset(), store=store)
    assert not (tmp_path / "renders" / "manifest.json").exists()


def test_confirmed_manifest_rejects_missing_timeline(tmp_path):
    """验收 5（M4-04）：scene + audio 齐备但无 timeline → reject（A-016）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    from src.core.artifacts import ArtifactStore
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.proposal import ProposalService
    from src.services.scene_plan import apply_scene
    store = ArtifactStore(str(tmp_path))
    for sid in ("ch_01_s01", "ch_01_s02"):
        r = propose_scene_from_plan(store, sid, preset=_preset())
        svc = ProposalService(str(store.root))
        svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                    "target": {"artifact_id": "scene", "step_id": sid},
                    "change_summary": "x", "impact_set": [],
                    "payload": r["payload"], "decision_origin": "system_default"})
        apply_scene(store, r["payload"]["scene"], r["proposal_id"])
    from src.modules.audio_runtime import MockProvider, run_audio
    run_audio(str(tmp_path), provider=MockProvider(), preset=_preset())
    assert store.read("timeline") is None  # 未组装时间事实层
    with pytest.raises(ValueError, match="缺失 timeline"):
        build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset(), store=store)
    assert not (tmp_path / "renders" / "manifest.json").exists()


def test_confirmed_manifest_partial_accept_rejects(tmp_path):
    """部分 accept → reject（缺任一 step 即拒绝，不产半成品计划）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    _accept_all_scenes(tmp_path, step_ids=("ch_01_s01",))
    with pytest.raises(ValueError, match="ch_01_s02"):
        build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                                 str(tmp_path), _preset())


def test_confirmed_manifest_stale_after_scene_revision(tmp_path):
    """验收 3：scene v1 → revision → v2 → render_manifest 单跳 stale（C-036）。"""
    _write_plan(tmp_path)
    _write_script(tmp_path)
    _write_outline(tmp_path)
    store = _accept_all_scenes(tmp_path)
    build_confirmed_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                             str(tmp_path), _preset(), store=store)
    assert store.is_stale("render_manifest") is False
    from src.services.scene_revision import apply_scene_revision
    v = apply_scene_revision(
        store, "ch_01_s01", "body",
        json.dumps([{"kind": "text", "content": "修订正文"}], ensure_ascii=False))
    assert v == 2
    assert store.is_stale("render_manifest") is True  # 单跳 stale


def test_preview_does_not_register_artifact(tmp_path):
    """preview 不注册 render_manifest 资产（transient 语义，无 stale 锚点）。"""
    from src.core.artifacts import ArtifactStore
    _write_plan(tmp_path)
    build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                           str(tmp_path), _preset())
    assert ArtifactStore(str(tmp_path)).read("render_manifest") is None


def test_preview_scene_type_maps_to_sceneir(tmp_path):
    """preview scene_type = SceneIR 映射（与 handoff 一致，非 scene_plan type）。"""
    _write_plan(tmp_path)
    build_preview_manifest(str(tmp_path / "scenes" / "scene_plan.json"),
                           str(tmp_path), _preset())
    data = json.loads((tmp_path / "renders" / "manifest.json").read_text("utf-8"))
    for ref in data["chapters"][0]["scene_refs"]:
        assert ref["scene_type"] == "statement"  # text → statement
        assert ref["scene_artifact_version"] is None
