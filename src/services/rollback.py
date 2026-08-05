"""Rollback 操作（ADR-001 / C-087 A4）— rollback = 创建新版本，历史不可变。

语义（Version Semantics Baseline 冻结）：
- 回滚不是恢复旧版本（不 delete v2），而是用旧版本内容创建新版本：
  v1 → v2 → v3（source=v1 内容，operation=rollback）
- script.versions/v{n}.json 快照是内容来源（C-083 落盘模式复用）
- 新版本写入后清 checkpoint audio——触发重生成链（Version Boundary
  Rule：影响 Narrative Meaning 的修改必须产生新 Timeline Version）
"""

from __future__ import annotations

import json

from pathlib import Path

from src.utils.file_io import read_json

SCRIPT_FILE = "planning/script.json"
SCRIPT_VERSIONS_DIR = "planning/script.versions"
SCRIPT_VERSION_FILE = "runtime/script_version.json"


def rollback_script(workspace_dir: str, target_version: int) -> dict:
    """script 回滚到 target_version 内容 → 创建新版本（vN+1）。

    返回 {"version": 新版本, "rollback_target": target_version,
    "parent": 旧版本}。历史不可变：v1..vN 快照全部保留。
    """
    ws = Path(workspace_dir)
    snap = ws / SCRIPT_VERSIONS_DIR / f"v{target_version}.json"
    if not snap.exists():
        raise ValueError(f"无 v{target_version} 快照——无法回滚")
    content = read_json(str(snap))

    ver_path = ws / SCRIPT_VERSION_FILE
    current = int((read_json(str(ver_path)) or {}).get("version", 1)) \
        if ver_path.exists() else 1

    # 当前版本（vN）快照先落——修改前内容，不可变历史（M6）
    vers_dir = ws / SCRIPT_VERSIONS_DIR
    vers_dir.mkdir(parents=True, exist_ok=True)
    (vers_dir / f"v{current}.json").write_text(
        json.dumps(read_json(str(ws / SCRIPT_FILE)), ensure_ascii=False),
        encoding="utf-8")

    # 根文件 → 目标版本内容（新版本 vN+1）
    script_path = ws / SCRIPT_FILE
    script_path.write_text(json.dumps(content, ensure_ascii=False),
                           encoding="utf-8")
    ver_path.parent.mkdir(parents=True, exist_ok=True)
    ver_path.write_text(json.dumps({
        "version": current + 1,
        "parent": current,
        "operation": "rollback",
        "rollback_target": target_version,
    }, ensure_ascii=False), encoding="utf-8")

    # 版本变化 → audio 必须重生成（清 checkpoint audio_generate）
    cp_path = ws / "runtime" / "checkpoint.json"
    if cp_path.exists():
        cp = read_json(str(cp_path))
        cp.setdefault("stages", {}).pop("audio_generate", None)
        from src.utils.file_io import write_json
        write_json(str(cp_path), cp)
    return {"version": current + 1, "parent": current,
            "rollback_target": target_version, "operation": "rollback"}
