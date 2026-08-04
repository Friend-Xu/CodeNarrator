"""QualitySnapshot 投影（M2 Commit 5）— observation，不是 authority。

C-020 / M2-Quality-Layer-Spec：Quality 唯一职责是告诉用户"这里有什么需要注意"，
不是告诉用户"系统认为这个结果好不好"。

- 快照 = Runtime Entity（belongs_to {artifact_id, artifact_version}），不可变追加归档
- 确定性检查（constraint_check 层）：length / style / entity 覆盖；
  fact_verification 是独立能力（M3+），M2 不虚假自动化（无 knowledge → checked）
- 无 score / quality level / blocking——Human Approval 是唯一裁决（Q-003 红线）
- 不把 audio duration deviation 自动判为质量问题（体验策略属 M3/M4，判断权留 Human）
"""

import json
from datetime import datetime, timezone

from src.core.artifacts import ArtifactStore
from src.core.models import QualitySnapshot
from src.services.revision import NARRATION_MAX_LEN, extract_terms
from src.utils.llm_text import FORBIDDEN_WORDS

POLICY = "constraint_check"


def _snapshot_id(store: ArtifactStore) -> str:
    """递增编号（归档只追加不删，文件数即安全序号）。"""
    archive = store.root / "quality" / "archive"
    n = len(list(archive.glob("qs_*.json"))) if archive.exists() else 0
    return f"qs_{n + 1:03d}"


def _checks_for(store: ArtifactStore, artifact_id: str, content: dict) -> tuple[list[dict], list[str]]:
    """确定性约束检查 → (checks, warnings)。只观察，不做价值判断。"""
    if artifact_id != "script":
        return [{"type": "constraint_check", "result": "checked",
                 "detail": f"{artifact_id} 无定义检查"}], []
    steps = [s for ch in content.get("chapters", []) for s in ch.get("steps", [])]
    checks = []
    for s in steps:
        n = s.get("narration", "")
        if len(n) > NARRATION_MAX_LEN:
            checks.append({"type": "length_check", "result": "fail",
                           "detail": f"{s['id']} narration {len(n)} 字 > {NARRATION_MAX_LEN}"})
        bad = [w for w in FORBIDDEN_WORDS if w in n]
        if bad:
            checks.append({"type": "style_check", "result": "warn",
                           "detail": f"{s['id']} 含书面词「{'、'.join(bad)}」"})
    # entity 覆盖：knowledge 事实术语 → 任一 narration 出现（观察缺失，不阻断）
    kn = store.read("knowledge")
    if kn:
        terms = {t for f in kn["content"].get("facts", []) for t in extract_terms(f.get("statement", ""))}
        missing = sorted(t for t in terms if not any(t in s.get("narration", "") for s in steps))
        if missing:
            checks.append({"type": "entity_integrity", "result": "fail",
                           "detail": f"材料术语未进脚本: {', '.join(missing[:5])}"})
        else:
            checks.append({"type": "entity_integrity", "result": "pass",
                           "detail": "材料术语已覆盖"})
    else:
        checks.append({"type": "entity_integrity", "result": "checked",
                       "detail": "无 knowledge，跳过（不虚假自动化）"})
    if not checks:
        checks.append({"type": "constraint_check", "result": "pass", "detail": "约束检查无异常"})
    warnings = [c["detail"] for c in checks if c["result"] in ("warn", "fail")]
    return checks, warnings


def evaluate(store: ArtifactStore, artifact_id: str = "script") -> dict:
    """对资产当前版本跑确定性检查 → 追加归档快照 + 更新 current.json。

    返回 QualitySnapshot dict（observation，无 score/level/blocking）。
    """
    doc = store.read(artifact_id)
    if not doc:
        raise RuntimeError(f"资产不存在: {artifact_id}")
    checks, warnings = _checks_for(store, artifact_id, doc["content"])
    snap = QualitySnapshot(
        snapshot_id=_snapshot_id(store),
        belongs_to={"artifact_id": artifact_id, "artifact_version": doc["version"]},
        policy=POLICY,
        checked_at=datetime.now(timezone.utc).isoformat(),
        checks=checks,
        warnings=warnings,
    ).model_dump()

    qdir = store.root / "quality"
    (qdir / "archive").mkdir(parents=True, exist_ok=True)
    (qdir / "archive" / f"{snap['snapshot_id']}.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    (qdir / "current.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    return snap


def quality_view(store: ArtifactStore) -> dict | None:
    """UI 投影：只暴露 observation（warning 列表），无 score/level（防伪权威）。"""
    cur = store.root / "quality" / "current.json"
    if not cur.exists():
        return None
    d = json.loads(cur.read_text(encoding="utf-8"))
    return {"snapshot_id": d["snapshot_id"],
            "artifact_id": d["belongs_to"]["artifact_id"],
            "artifact_version": d["belongs_to"]["artifact_version"],
            "checked_at": d["checked_at"],
            "warning_count": len(d["warnings"]),
            "warnings": d["warnings"]}
