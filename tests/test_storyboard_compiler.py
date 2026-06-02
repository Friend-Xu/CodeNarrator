"""Tests for Storyboard Compiler."""

import json
import os
import tempfile

from src.modules.storyboard_compiler import compile_project


def _write_ir(tmpdir, ir_data):
    path = os.path.join(tmpdir, "project_ir.json")
    with open(path, "w") as f:
        json.dump(ir_data, f)
    return path


def test_compiles_minimal_ir():
    tmp = tempfile.mkdtemp()
    ir_data = {
        "title": "Test", "source_path": "",
        "chapters": [{
            "id": "ch_01", "title": "Ch1",
            "nodes": [
                {"id": "n_001", "chapter_id": "ch_01", "purpose": "intro",
                 "narration_text": "hello"},
                {"id": "n_002", "chapter_id": "ch_01", "purpose": "body",
                 "narration_text": "world", "hook": "Why?", "payoff": "Because"},
                {"id": "n_003", "chapter_id": "ch_01", "purpose": "end",
                 "narration_text": "done", "shot_plan": "diagram", "visual_goal": "show"},
            ]
        }]
    }
    path = _write_ir(tmp, ir_data)
    sp = compile_project(path, tmp)

    with open(sp) as f:
        scene = json.load(f)
    assert len(scene["chapters"]) == 1
    steps = scene["chapters"][0]["steps"]
    assert len(steps) >= 3

    script_path = os.path.join(tmp, "planning", "script.json")
    with open(script_path) as f:
        script = json.load(f)
    assert len(script["sections"]) == 1
    assert len(script["sections"][0]["narration"]) == 3

    outline_path = os.path.join(tmp, "planning", "outline.json")
    with open(outline_path) as f:
        outline = json.load(f)
    assert len(outline["chapters"]) == 1


def test_compiles_empty_ir():
    tmp = tempfile.mkdtemp()
    ir_data = {"title": "Empty", "source_path": "", "chapters": []}
    path = _write_ir(tmp, ir_data)
    sp = compile_project(path, tmp)

    with open(sp) as f:
        scene = json.load(f)
    assert scene["chapters"] == []


def test_hook_generates_extra_step():
    tmp = tempfile.mkdtemp()
    ir_data = {
        "title": "Test", "source_path": "",
        "chapters": [{
            "id": "ch_01", "title": "Ch1",
            "nodes": [
                {"id": "n_001", "chapter_id": "ch_01", "purpose": "p1",
                 "narration_text": "t1", "hook": "Why?", "payoff": "Because",
                 "shot_plan": "diagram", "visual_goal": "show"},
            ]
        }]
    }
    path = _write_ir(tmp, ir_data)
    sp = compile_project(path, tmp)

    with open(sp) as f:
        scene = json.load(f)
    steps = scene["chapters"][0]["steps"]
    assert len(steps) == 4  # title + narration + hook + shot
    types = [s["type"] for s in steps]
    assert types.count("text") == 3
    assert types.count("diagram") == 1


def test_node_without_hook_or_shot():
    tmp = tempfile.mkdtemp()
    ir_data = {
        "title": "Test", "source_path": "",
        "chapters": [{
            "id": "ch_01", "title": "Ch1",
            "nodes": [
                {"id": "n_001", "chapter_id": "ch_01", "purpose": "simple",
                 "narration_text": "just text"},
            ]
        }]
    }
    path = _write_ir(tmp, ir_data)
    sp = compile_project(path, tmp)

    with open(sp) as f:
        scene = json.load(f)
    steps = scene["chapters"][0]["steps"]
    assert len(steps) == 2  # title + narration only
