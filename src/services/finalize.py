"""Export Hardening（M2 Commit 6）— final artifact 两阶段事务。

- propose（ProposalService 承载，不落资产）→ apply（创建 final 资产）
- final 资产 = 版本化注册：generated_from 带版本（scene + audio_* + subtitle_*）；
  script 变更经 audio/subtitle 链传播 → final stale（E-004），系统知道需重导出
- 失败边界（E-005）：不写 status=failed——Artifact State 只有 draft|approved，
  失败属 Task/System 层（error），资产不落盘
- 产物 = manifest（锁定的资产版本清单，真实可用的导出注册）；
  MP4 渲染是 M4 Render Pipeline 范围
"""

import json
import time

from src.core.artifacts import ArtifactStore

FINAL_ARTIFACT = "final"


def dependencies(store: ArtifactStore) -> list[dict]:
    """参与导出的资产版本清单（存在才列：scene + 所有 audio_*/subtitle_*）。"""
    deps = []
    for aid in store.all_artifacts():
        if aid == "scene" or aid.startswith("audio_") or aid.startswith("subtitle_"):
            doc = store.read(aid)
            deps.append({"artifact": aid, "version": doc["version"]})
    return deps


def apply_finalize(store: ArtifactStore) -> dict:
    """创建 final 资产：注册表 + 版本化 manifest 文件。

    前置校验失败 → 抛错（调用方捕获，不落盘——E-005）。成功 → status=approved
    （apply 即 Human 确认），generated_from 带版本（E-003）。
    """
    if not store.read("scene"):
        raise RuntimeError("scene 不存在，先 propose_scene 并确认")

    title = (store.read("material") or {}).get("content", {}).get("title", "?")
    deps = dependencies(store)
    fdir = store.root / "final"
    fdir.mkdir(parents=True, exist_ok=True)
    version = store.current_version(FINAL_ARTIFACT) + 1
    rel_path = f"final/{FINAL_ARTIFACT}_v{version}.json"

    manifest = {"artifact_id": FINAL_ARTIFACT, "version": version,
                "title": title, "exported_at": round(time.time(), 2),
                "dependencies": deps}
    (store.root / rel_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    content = {"path": rel_path, "title": title,
               "exported_at": manifest["exported_at"], "dependencies": deps}
    v = store.write(FINAL_ARTIFACT, content, generated_from=deps, status="approved")
    return {"ok": True, "artifact_id": FINAL_ARTIFACT, "version": v,
            "path": rel_path, "dependencies": deps}
