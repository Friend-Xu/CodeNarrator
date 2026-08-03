"""services/project.py 单测 — Project Lifecycle Entry（P2）。

创建 = Workspace Bootstrap（§6.1 骨架），GUI 不得自行 mkdir；
已存在且非空 → 拒绝不覆盖（P2 Case 3）。
"""

import json

import pytest

from src.services import project


def test_create_bootstraps_skeleton(tmp_path):
    ws = tmp_path / "p1"
    r = project.create(str(ws), "demo")
    assert r["ok"] and r["project_name"] == "demo"
    for sub in ("scenes", "previews", "assets", "versions", "session", "quality"):
        assert (ws / sub).is_dir()
    info = json.loads((ws / "project.json").read_text(encoding="utf-8"))
    assert info["project_name"] == "demo" and info["template"] == "default"


def test_create_rejects_nonempty_existing(tmp_path):
    ws = tmp_path / "p1"
    ws.mkdir()
    (ws / "leftover.txt").write_text("x", encoding="utf-8")
    with pytest.raises(FileExistsError, match="拒绝覆盖"):
        project.create(str(ws), "demo")


def test_create_allows_empty_existing_dir(tmp_path):
    ws = tmp_path / "p1"
    ws.mkdir()  # 空目录 → 复用补全骨架
    r = project.create(str(ws), "demo")
    assert r["ok"] and (ws / "project.json").exists()


def test_create_rejects_unknown_template(tmp_path):
    with pytest.raises(ValueError, match="default"):
        project.create(str(tmp_path / "p"), "demo", template="youtube")


def test_list_projects_scans_project_json(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "project.json").write_text('{"project_name": "A项目"}', encoding="utf-8")
    (tmp_path / "b").mkdir()  # 无 project.json → 不算项目
    (tmp_path / "notdir.json").write_text("{}", encoding="utf-8")
    assert project.list_projects(str(tmp_path)) == [
        {"name": "A项目", "workspace_path": str(tmp_path / "a")}]
