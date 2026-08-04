"""Artifact Runtime — 版本化写 + 依赖传播 + stale 纯计算 + Regeneration Planner。

对齐 Runtime-State v2.3.1（C-010 契约差异表）：
- 事实字段无下划线：artifact_id / version / status / updated_at / generated_from / content
- generated_from 携带版本 {artifact, version}；依赖边版本差驱动 stale（纯计算，无 mark_stale）
- 命名约定：<artifact_id>_v<version>.json（如 audio_n_001_v3.json）→ 解析出 (artifact_id, version)
"""

import json
import re
import time
from pathlib import Path

VERSION_FILE = re.compile(r"^(?P<artifact>.+)_v(?P<version>\d+)\.json$")

# 根目录中的非资产文件（§6.1 根目录本就含 stale_index/design_token 等非资产文件；
# 项目元数据与旧版运行时实体状态同列），不计入资产集合
# （runtime entity 现归 session/ 子目录，天然不被根目录扫描）
_NON_ARTIFACT_FILES = {".stale_cache.json", "stale_index.json", "material_requests.json",
                       "project.json", "design_token.json"}


class ArtifactStore:
    def __init__(self, workspace_dir: str):
        self.root = Path(workspace_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.versions_dir = self.root / "versions"
        self.versions_dir.mkdir(exist_ok=True)

    # ── 读写 ───────────────────────────────────────────────

    def write(self, artifact_id: str, content: dict, generated_from: list[dict] | None = None,
              status: str = "draft", meta: dict | None = None) -> int:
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
        if meta is not None:
            doc["meta"] = meta  # 消费状态等 doc 层元数据（C-050 ③：不进 content）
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

    def approve(self, artifact_id: str, content: dict | None = None) -> int:
        """状态转移 draft → approved（当前指针写，不产生新版本文件）。

        对齐 Runtime-State 4.1：draft → approved 版本不变——status 转移不是
        内容创作变化；bump 版本会使下游 generated_from 边版本差 → 假失效
        （scene 被无谓标记 stale 重生成）。versions/ 保持不可变。
        content 可选：嵌套状态写回（如 step.status 存在 script content 内）。
        """
        cur = self.read(artifact_id)
        if not cur:
            return 0
        cur["status"] = "approved"
        if content is not None:
            cur["content"] = content
        cur["updated_at"] = round(time.time(), 2)
        (self.root / f"{artifact_id}.json").write_text(
            json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        return cur["version"]

    def update_content(self, artifact_id: str, content: dict,
                       generated_from: list[dict] | None = None) -> int:
        """当前指针内容写（嵌套状态写回，如 step.status）：不产生新版本。

        与 approve 的区别：不动资产级 status（步骤级状态转移不改资产状态）。
        generated_from 可选：确定性重组装 reconcile 时刷新依赖边到当前
        版本——内容不变 → 不 bump 版本 → 不制造下游假 stale（C-044；
        versions/ 保持不可变，只动根指针）。
        """
        cur = self.read(artifact_id)
        if not cur:
            return 0
        cur["content"] = content
        if generated_from is not None:
            cur["generated_from"] = generated_from
        cur["updated_at"] = round(time.time(), 2)
        (self.root / f"{artifact_id}.json").write_text(
            json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        return cur["version"]

    # ── 命名约定解析 ───────────────────────────────────────

    @staticmethod
    def parse_artifact_filename(filename: str) -> tuple[str, int] | None:
        """audio_n_001_v3.json → ('audio_n_001', 3)；非版本文件名 → None。"""
        m = VERSION_FILE.match(filename)
        if not m:
            return None
        return m.group("artifact"), int(m.group("version"))

    # ── stale 纯计算（无 mark_stale；读取时计算 + 索引缓存）──

    def stale_edges(self, artifact_id: str) -> list[dict]:
        cur = self.read(artifact_id)
        if not cur:
            return []
        return [e for e in cur.get("generated_from", [])
                if self.current_version(e["artifact"]) != e["version"]]

    def is_stale(self, artifact_id: str) -> bool:
        return bool(self.stale_edges(artifact_id))

    def _cache_key(self) -> str:
        return "|".join(f"{p.name}:{p.stat().st_mtime_ns}"
                        for p in sorted(self.versions_dir.glob("*_v*.json")))

    def stale_view(self) -> list[str]:
        """派生视图：索引缓存（stale_index.json，§6.1 命名），键 = versions 目录指纹。

        缓存可删除重建（Derived Cache，非 Source of Truth）；永不写入资产文档。
        """
        cache_p = self.root / "stale_index.json"
        cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
        key = self._cache_key()
        if cache.get("key") != key:
            cache = {"key": key,
                     "stale": [a for a in self.all_artifacts() if self.is_stale(a)]}
            cache_p.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        return cache["stale"]

    def all_artifacts(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.json")
                      if p.name not in _NON_ARTIFACT_FILES)

    # ── Regeneration Planner（按 stale 顺序只重生成受影响资产）──

    def dependents(self, artifact_id: str) -> list[str]:
        return [a for a in self.all_artifacts()
                if any(e["artifact"] == artifact_id for e in
                       (self.read(a) or {}).get("generated_from", []))]

    def regeneration_plan(self, changed: str) -> list[str]:
        """改上游 changed → 下游 BFS（保持依赖顺序），只含受影响资产。"""
        plan, frontier, seen = [], [changed], set()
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
