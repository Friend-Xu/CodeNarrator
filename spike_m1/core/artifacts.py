"""Artifact Runtime — 按 Runtime-State v2.3.1 正式契约实现（C-010 对齐）。

契约要点（与 M0 spike 差异，见 Runtime-State 6.4）：
- 事实字段无下划线：artifact_id / version / status / updated_at / generated_from / content
- generated_from 携带版本：{artifact, version}
- 无 mark_stale / clear_stale / stale_list：stale 纯计算（读取时）+ 索引缓存
- stale 规则：current_version(from) != edge.version → stale
"""

import json
import time
from pathlib import Path

EDGE_VERSION_KEY = "version"


class ArtifactStore:
    def __init__(self, workspace_dir: str):
        self.root = Path(workspace_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.versions_dir = self.root / "versions"
        self.versions_dir.mkdir(exist_ok=True)

    # ── 读写 ───────────────────────────────────────────────

    def write(self, artifact_id: str, content: dict, generated_from: list[dict] | None = None,
              status: str = "draft") -> int:
        cur = self.read(artifact_id)
        version = (cur["version"] if cur else 0) + 1
        doc = {
            "artifact_id": artifact_id,
            "version": version,
            "status": status,
            "updated_at": round(time.time(), 2),
            "generated_from": generated_from or [],
            "content": content,
        }
        (self.versions_dir / f"{artifact_id}_v{version}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        (self.root / f"{artifact_id}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        return version

    def read(self, artifact_id: str) -> dict | None:
        p = self.root / f"{artifact_id}.json"
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def read_version(self, artifact_id: str, version: int) -> dict | None:
        p = self.versions_dir / f"{artifact_id}_v{version}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def current_version(self, artifact_id: str) -> int:
        cur = self.read(artifact_id)
        return cur["version"] if cur else 0

    def approve(self, artifact_id: str) -> int:
        cur = self.read(artifact_id)
        if not cur:
            return 0
        return self.write(artifact_id, cur["content"], cur["generated_from"], status="approved")

    # ── stale 纯计算（无 mark_stale）────────────────────────

    def _edge_stale(self, edge: dict) -> bool:
        """依赖边 {artifact, version} → 上游当前版本 != 边记录版本 → 该边失效。"""
        cur = self.current_version(edge["artifact"])
        return cur != edge[EDGE_VERSION_KEY]

    def stale_edges(self, artifact_id: str) -> list[dict]:
        cur = self.read(artifact_id)
        if not cur:
            return []
        return [e for e in cur.get("generated_from", []) if self._edge_stale(e)]

    def is_stale(self, artifact_id: str) -> bool:
        return bool(self.stale_edges(artifact_id))

    # ── 索引缓存（stale 派生视图，永不写入资产文档）────────

    def _cache(self) -> dict:
        p = self.root / ".stale_cache.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def _write_cache(self, cache: dict) -> None:
        (self.root / ".stale_cache.json").write_text(
            json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

    def stale_view(self) -> list[str]:
        """派生视图：读取时计算 + 缓存。索引 = 所有资产 stale 标记。"""
        cache = self._cache()
        if cache.get("key") == self._cache_key():
            return cache["stale"]
        stale = [a for a in self.all_artifacts() if self.is_stale(a)]
        self._write_cache({"key": self._cache_key(), "stale": stale})
        return stale

    def _cache_key(self) -> str:
        parts = []
        for p in sorted(self.versions_dir.glob("*_v*.json")):
            parts.append(f"{p.name}:{p.stat().st_mtime_ns}")
        return "|".join(parts)

    def all_artifacts(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.json")
                      if p.name != ".stale_cache.json")

    # ── Regeneration Planner（按 stale 顺序只重生成受影响资产）──

    def dependents(self, artifact_id: str) -> list[str]:
        """直接下游（引用图中的依赖方，反向）。"""
        return [a for a in self.all_artifacts()
                if any(e["artifact"] == artifact_id for e in
                       (self.read(a) or {}).get("generated_from", []))]

    def regeneration_plan(self, changed: str) -> list[str]:
        """改上游 changed → 下游 stale 排序（BFS，保持依赖顺序）。"""
        plan, frontier = [], [changed]
        seen = set()
        while frontier:
            nxt = []
            for a in frontier:
                for dep in self.dependents(a):
                    if dep not in seen:
                        seen.add(dep)
                        plan.append(dep)
                        nxt.append(dep)
            frontier = nxt
        return plan
