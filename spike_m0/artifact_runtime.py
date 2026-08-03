"""Artifact Runtime (M0 spike 版)：版本化写入 + 依赖记录 + stale 失效传播。

验证点：Artifact 写入带版本号；generated_from 依赖；修改上游 → 下游标记 stale。
"""

import json
import time
from pathlib import Path


class ArtifactStore:
    def __init__(self, workspace_dir: str):
        self.root = Path(workspace_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.versions_dir = self.root / "versions"
        self.versions_dir.mkdir(exist_ok=True)

    def write(self, name: str, data: dict, generated_from: list[str] | None = None) -> int:
        cur = self.read(name)
        version = (cur.get("_version", 0) if cur else 0) + 1
        doc = {
            "_version": version,
            "_updated_at": round(time.time(), 2),
            "_generated_from": generated_from or [],
            "_stale": False,
            **data,
        }
        (self.versions_dir / f"{name}_v{version}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (self.root / f"{name}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return version

    def read(self, name: str) -> dict | None:
        p = self.root / f"{name}.json"
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def versions_of(self, name: str) -> list[str]:
        return sorted(str(p.name) for p in self.versions_dir.glob(f"{name}_v*.json"))

    def mark_stale(self, artifact_id: str) -> None:
        """标记下游资产失效（可编辑性的核心：改一处 → 下游 stale）。"""
        p = self.root / "stale.json"
        stale = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        if artifact_id not in stale:
            stale.append(artifact_id)
        p.write_text(json.dumps(stale, ensure_ascii=False, indent=2), encoding="utf-8")

    def clear_stale(self, artifact_id: str) -> None:
        p = self.root / "stale.json"
        if not p.exists():
            return
        stale = json.loads(p.read_text(encoding="utf-8"))
        if artifact_id in stale:
            stale.remove(artifact_id)
        p.write_text(json.dumps(stale, ensure_ascii=False, indent=2), encoding="utf-8")

    def stale_list(self) -> list[str]:
        p = self.root / "stale.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
