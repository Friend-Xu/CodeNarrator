"""素材收集（spike 版）：文章/目录 → material.json + AssetRequirement 派生视图。

对齐：UserWorkflow 5 素材池与资产需求 / Runtime-State Entity Registry。
素材缺失不阻塞生成：AssetRequirement 允许 requested 状态，场景占位符渲染（A-001）。
"""

import json
from pathlib import Path

from spike_m1.core.artifacts import ArtifactStore

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".rst"}


def collect(source_path: str, store: ArtifactStore) -> dict:
    """读取素材 → material.json（版本化写入）。"""
    sp = Path(source_path)
    if not sp.exists():
        raise FileNotFoundError(source_path)

    if sp.is_file():
        text = sp.read_text(encoding="utf-8", errors="ignore")
        material = {
            "title": sp.stem,
            "source_type": "file",
            "source": str(sp),
            "size_chars": len(text),
            "files": [sp.name],
        }
    else:
        files = [str(p.relative_to(sp)) for p in sorted(sp.rglob("*"))
                 if p.is_file() and p.suffix in TEXT_SUFFIXES][:30]
        readme = sp / "README.md"
        title = (readme.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
                 if readme.exists() else sp.name)
        material = {
            "title": title,
            "source_type": "dir",
            "source": str(sp),
            "file_count": len(files),
            "files": files,
        }

    version = store.write("material", material)
    return {"ok": True, "title": material["title"], "version": version}


def asset_requirements(store: ArtifactStore) -> list[dict]:
    """AssetRequirement 派生视图（素材池上的计算视图，不写入资产文档）。

    spike 简化：从 material 内容派生"视觉素材需求"。真实实现由 Scene Planning
    按 scene 的 reference 声明聚合（A-005：Scene IR 只声明依赖、不携带生命周期）。
    """
    mat = store.read("material")
    if not mat:
        return []
    return [{
        "asset_id": "asset_001",
        "description": "Claude Code 设置页面截图（spike 占位需求）",
        "status": "requested",  # requested / resolved / skipped
        "referenced_by": ["scene_001"],
        "source": "derived_from_material",
    }]
