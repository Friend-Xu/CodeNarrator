"""项目生命周期（P2：Project Lifecycle Entry）— Application Shell 的 Runtime 初始化。

创建 = Workspace Bootstrap（按 Runtime-State 6.1 目录契约），GUI 不得自行 mkdir：
Create Project Button → Workflow Action → ProjectService.create() → Bootstrap。

Project State（P2-04）：只 exists / opened——项目是容器，不引入 creating/analyzing/ready
（Runtime 三层状态已存在，项目不新增状态）。

P2 不做：项目向导 / 模板系统（M1 仅 default，保留接口）/ 项目管理器（排序/搜索/标签）。
"""

import json
import time
from pathlib import Path

TEMPLATES = ("default",)

# §6.1 目录契约（scenes/previews/assets/versions/session/quality + 根指针 + stale_index）
_SUBDIRS = ("scenes", "previews", "assets", "versions", "session", "quality")


def create(workspace_dir: str, project_name: str, template: str = "default") -> dict:
    """创建项目：校验 + Bootstrap 骨架 + project.json。已存在且非空 → 拒绝（不覆盖）。

    空目录可复用（补全骨架）；非空目录返回错误（P2 Case 3）。
    """
    if template not in TEMPLATES:
        raise ValueError(f"模板仅支持 default: {template}")
    root = Path(workspace_dir)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"workspace 已存在且非空，拒绝覆盖: {workspace_dir}")
    root.mkdir(parents=True, exist_ok=True)
    for sub in _SUBDIRS:
        (root / sub).mkdir(exist_ok=True)
    (root / "project.json").write_text(json.dumps({
        "project_name": project_name,
        "template": template,
        "workspace_path": str(root.resolve()),
        "created_at": round(time.time(), 2),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "project_name": project_name,
            "workspace_path": str(root.resolve())}


def list_projects(base_dir: str) -> list[dict]:
    """扫描 base_dir 下含 project.json 的子目录（M1：仅 name + path）。"""
    base = Path(base_dir)
    if not base.exists():
        return []
    out = []
    for p in sorted(base.iterdir()):
        meta = p / "project.json"
        if p.is_dir() and meta.exists():
            try:
                info = json.loads(meta.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                info = {}
            out.append({"name": info.get("project_name", p.name),
                        "workspace_path": str(p)})
    return out
