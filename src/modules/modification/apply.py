"""候选落盘（C-083）— 仅 Approval 后调用（C-036 Rule 4：Human Decision →
Artifact Version）。

script.json 是新链 planning **文件**（非 ArtifactStore 资产）——v0 用
文件级版本化满足 M6 Version Integrity：
- apply 前把当前版本快照到 planning/script.versions/v{n}.json（v1 immutable）
- 根文件 planning/script.json → 候选内容（v2）
- 版本计数 runtime/script_version.json（+1 后写回）
"""

from __future__ import annotations

import json

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.utils.file_io import read_json

SCRIPT_FILE = "planning/script.json"
SCRIPT_VERSIONS_DIR = "planning/script.versions"
SCRIPT_VERSION_FILE = "runtime/script_version.json"


def apply_candidate(store: ArtifactStore, payload: dict) -> int:
    """候选落盘 → script.json 新版本（v1 快照保留）。返回新版本号。"""
    ws = Path(store.root)
    script_path = ws / SCRIPT_FILE
    if not script_path.exists():
        raise RuntimeError("script 不存在——先创建剧本工作区")
    content = read_json(str(script_path))

    ver_path = ws / SCRIPT_VERSION_FILE
    version = int((read_json(str(ver_path)) or {}).get("version", 1)) \
        if ver_path.exists() else 1

    # v1（当前版本）快照——修改前内容，不可变历史（M6）
    vers_dir = ws / SCRIPT_VERSIONS_DIR
    vers_dir.mkdir(parents=True, exist_ok=True)
    (vers_dir / f"v{version}.json").write_text(
        json.dumps(content, ensure_ascii=False), encoding="utf-8")

    candidate = payload.get("candidate") or {}
    applied = 0
    for sec in content.get("sections", []):
        for n in sec.get("narration", []):
            if n.get("id") in candidate:
                n["text"] = candidate[n["id"]]
                applied += 1
    if applied == 0:
        raise ValueError("候选与 script narration 无交集——proposal 已过期")

    # 根文件 → 新内容（v2）
    script_path.write_text(json.dumps(content, ensure_ascii=False),
                           encoding="utf-8")
    ver_path.parent.mkdir(parents=True, exist_ok=True)
    ver_path.write_text(json.dumps({"version": version + 1}, ensure_ascii=False),
                        encoding="utf-8")

    # script 版本变化 → audio 必须重生成（清空 checkpoint audio_generate
    # states——run_audio 不再 skip 旧音频；新旁白配新音频，M4 产物一致）
    cp_path = ws / "runtime" / "checkpoint.json"
    if cp_path.exists():
        cp = read_json(str(cp_path))
        cp.setdefault("stages", {}).pop("audio_generate", None)
        from src.utils.file_io import write_json
        write_json(str(cp_path), cp)
    return version + 1


def derive_impact(workspace_dir: str, payload: dict) -> dict:
    """Expected Impact 派生（确定性，复用 M7-02 语义：影响 = 目标 scene +
    timeline 段 + 生产链 stale 单跳）。"""
    target = payload.get("target", {})
    scenes: list[str] = []
    timeline_sec: list[str] = []

    plan = read_json(f"{workspace_dir}/scenes/scene_plan.json")
    if plan:
        for ch in plan.get("chapters", []):
            for s in ch.get("steps", []):
                if target.get("level") == "chapter" and ch.get("id") == target.get("ref"):
                    scenes.append(s["step_id"])
                elif target.get("level") == "scene" and s.get("step_id") == target.get("ref"):
                    scenes.append(s["step_id"])
                elif target.get("level") == "narrative_unit" and s.get("narration_ref") == target.get("ref"):
                    scenes.append(s["step_id"])

    from src.core.artifacts import ArtifactStore
    tl = ArtifactStore(workspace_dir).read("timeline")
    if tl:
        for tr in tl["content"].get("tracks", []):
            if tr.get("type") != "scene":
                continue
            for it in tr.get("items", []):
                ref = it.get("ref", "")
                if any(ref == f"scene_{sid}" for sid in scenes):
                    timeline_sec.append(f"{it.get('start', 0):.1f}-{it.get('end', 0):.1f}")

    return {
        "scenes": scenes,
        "timeline_sec": timeline_sec,
        "voice_regeneration": True,
        "artifacts_stale": ["audio_manifest", "timeline", "render_execution",
                            "final_artifact"],
    }
