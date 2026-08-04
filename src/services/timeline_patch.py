"""TimelinePatch 落盘（M5-02）——timeline/patches/patch_<seq>.json。

对齐 ArtifactStore 约定：patch_id 由存储分配（seq 递增），文件名 = patch_id；
timeline 本身仍是普通 ArtifactStore artifact（根指针 + versions/ 平铺，
不特殊化——C-048 ②）；patches/ 目录模式对齐 audio/boundaries（C-044）。
inverse：回滚 = 反向 patch（C-048 ⑤：before/after 互换 + delta 取反）。
"""

import json
import re
from pathlib import Path

from src.models.timeline_patch import TimelinePatch

PATCHES_DIR = "timeline/patches"
_PATCH_FILE = re.compile(r"^patch_(\d+)\.json$")


def _patches_dir(workspace_dir: str) -> Path:
    p = Path(workspace_dir) / PATCHES_DIR
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_patch(workspace_dir: str, patch: TimelinePatch) -> str:
    """落盘 patch → 分配 patch_id（seq 递增，同 ArtifactStore 版本递增模式）。"""
    seqs = [int(m.group(1)) for f in _patches_dir(workspace_dir).glob("patch_*.json")
            if (m := _PATCH_FILE.match(f.name))]
    seq = (seqs[-1] + 1) if seqs else 1
    patch_id = f"patch_{seq:03d}"
    stored = patch.model_copy(update={"patch_id": patch_id})
    (_patches_dir(workspace_dir) / f"{patch_id}.json").write_text(
        json.dumps(stored.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return patch_id


def load_patch(workspace_dir: str, patch_id: str) -> TimelinePatch:
    p = _patches_dir(workspace_dir) / f"{patch_id}.json"
    if not p.exists():
        raise KeyError(f"未知 patch: {patch_id}")
    return TimelinePatch.model_validate(json.loads(p.read_text(encoding="utf-8")))


def list_patches(workspace_dir: str) -> list[str]:
    return sorted(f.stem for f in _patches_dir(workspace_dir).glob("patch_*.json"))


def inverse(patch: TimelinePatch) -> TimelinePatch:
    """反向 patch（回滚）：before/after 互换 + delta 取反；patch_id 由下次 save 分配。"""
    return patch.model_copy(update={
        "patch_id": "",
        "delta_sec": -patch.delta_sec,
        "before": patch.after,
        "after": patch.before,
    })
