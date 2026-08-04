"""Audio Runtime 测试 — M4-03（C-043）。

验收锚点：Artifact Boundary（script 不被修改）/ Resume（只重试失败章）/
Manifest Integration（清单溯源）/ Provider Swap（只改产物）。
"""

import json

import pytest

from src.core.artifacts import ArtifactStore
from src.modules.audio_runtime import MockProvider, resolve_voice_identity, run_audio
from src.modules.preset_registry import PresetRegistry


def _module_ws(tmp_path, chapters=("ch_01", "ch_02", "ch_03")):
    """模块管线 workspace：planning/script.json + config/preset + checkpoint。"""
    script = {"script_id": "权限模式", "sections": [
        {"section_id": cid, "title": f"章节 {i}",
         "narration": [{"id": f"n_{i:03d}", "text": f"第{i}节正文内容。",
                        "target_seconds": 8}]}
        for i, cid in enumerate(chapters, start=1)]}
    planning = tmp_path / "planning"
    planning.mkdir(parents=True, exist_ok=True)
    (planning / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "preset.json").write_text(
        json.dumps(PresetRegistry().get("technical_explainer").model_dump(),
                   ensure_ascii=False), encoding="utf-8")
    runtime = tmp_path / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "checkpoint.json").write_text(
        json.dumps({"stages": {}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _preset(preset_id="technical_explainer"):
    return PresetRegistry().get(preset_id)


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _manifest(ws) -> dict:
    """audio_manifest artifact 内容（C-044 ④：版本化，非 audio/ 裸文件）。"""
    from src.core.artifacts import ArtifactStore
    doc = ArtifactStore(str(ws)).read("audio_manifest")
    assert doc is not None
    return doc["content"]


def _boundaries(ws, chapter_id) -> dict:
    return _read(ws / "audio" / "boundaries"
                 / f"chapter_{chapter_id}.boundaries.json")


def _script_before(tmp_path) -> str:
    return (tmp_path / "planning" / "script.json").read_text("utf-8")


# ── 全链生成 ──────────────────────────────────────────────────────────

def test_run_audio_generates_chapter_artifacts(tmp_path):
    """narration → per-chapter mp3 + audio_manifest.json（产物 + 输入快照）。"""
    ws = _module_ws(tmp_path)
    r = run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert r["ok"] and r["failed"] == []
    assert len(r["chapters"]) == 3
    for ch in r["chapters"]:
        p = ws / ch["audio_artifact"]
        assert p.exists() and p.stat().st_size > 0

    m = _manifest(ws)
    assert m["audio_manifest_version"] == "1.0"
    assert m["source_context"]["preset_id"] == "technical_explainer"
    assert m["voice_identity"]["voice_id"] == "zh-CN-XiaoxiaoNeural"
    assert m["voice_identity"]["provider"] == "edge_tts"
    ch = m["chapters"][0]
    assert ch["chapter_id"] == "ch_01"
    assert ch["narration_ref"] == "script/ch_01"
    assert ch["audio_artifact"].startswith("audio/artifacts/")
    assert ch["duration"] > 0


def test_run_audio_artifact_boundary_script_untouched(tmp_path):
    """验收 1：audio 生成 = artifact 创建，script 不被修改。"""
    ws = _module_ws(tmp_path)
    before = _script_before(tmp_path)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    after = _script_before(tmp_path)
    assert before == after  # script.json 字节不变
    from src.core.artifacts import ArtifactStore
    assert ArtifactStore(str(ws)).read("audio_manifest") is not None  # 版本化清单已建


def test_run_audio_voice_from_preset_direction(tmp_path):
    """voice_direction 消费：documentary（calm）→ 确定性 voice_id 映射。"""
    ws = _module_ws(tmp_path)
    r = run_audio(str(ws), provider=MockProvider(), preset=_preset("documentary_story"))
    assert r["voice_identity"]["voice_id"] == "zh-CN-YunjianNeural"  # calm 映射
    m = _manifest(ws)
    assert m["voice_identity"]["voice_id"] == "zh-CN-YunjianNeural"


def test_run_audio_m3_identity_priority(tmp_path):
    """M3 voice_identity 资产（Human 决策）优先于 preset 映射。"""
    ws = _module_ws(tmp_path)
    store = ArtifactStore(str(ws))
    store.write("voice_identity",
                {"identity": {"voice_id": "zh-CN-YunxiNeural", "persona": "专业"},
                 "expressions": {}})
    r = run_audio(str(ws), provider=MockProvider(), preset=_preset("documentary_story"))
    assert r["voice_identity"]["voice_id"] == "zh-CN-YunxiNeural"  # Human 决策优先


def test_run_audio_no_preset_default_voice(tmp_path):
    ws = _module_ws(tmp_path)
    r = run_audio(str(ws), provider=MockProvider(), preset=None)
    assert r["voice_identity"]["voice_id"] == "zh-CN-XiaoxiaoNeural"
    m = _manifest(ws)
    assert m["source_context"]["preset_id"] == "default"


# ── Resume（验收 2）────────────────────────────────────────────────────

class _FlakyProvider(MockProvider):
    """指定章节抛 TTS 失败（模拟网络/服务故障）。"""

    def __init__(self, fail_on=("ch_03",)):
        super().__init__()
        self.fail_on = set(fail_on)
        self.calls = []

    def generate_audio(self, text, voice_identity, output_path):
        self.calls.append(output_path)
        if any(f in output_path for f in self.fail_on):
            raise RuntimeError("模拟 TTS 失败")
        return super().generate_audio(text, voice_identity, output_path)


def test_run_audio_failure_records_failed(tmp_path):
    """ch3 TTS 失败 → failed 记录，ch1/2 产物落盘，不中断整批。"""
    ws = _module_ws(tmp_path)
    provider = _FlakyProvider()
    r = run_audio(str(ws), provider=provider, preset=_preset())
    assert r["failed"] == ["ch_03"]
    assert len(r["chapters"]) == 2
    cp = _read(ws / "runtime" / "checkpoint.json")["stages"]["audio_generate"]
    assert cp == {"ch_01": "done", "ch_02": "done", "ch_03": "failed"}


def test_run_audio_resume_retries_only_failed(tmp_path):
    """验收 2：ch3 failed → resume 只重试 ch3（ch1/2 skip，不重新生成）。"""
    ws = _module_ws(tmp_path)
    bad = _FlakyProvider()
    run_audio(str(ws), provider=bad, preset=_preset())
    bad_calls = len(bad.calls)

    good = MockProvider()
    r = run_audio(str(ws), provider=good, preset=_preset())
    assert r["skipped"] == ["ch_01", "ch_02"]  # done 章节跳过
    assert r["failed"] == []
    assert len(r["chapters"]) == 3  # 清单累积：2 skip + 1 新生成（验收 2）
    # 全部 done → 再次运行全 skip（清单保留，产物不重建）
    r2 = run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert r2["skipped"] == ["ch_01", "ch_02", "ch_03"]
    assert len(r2["chapters"]) == 3  # 累积清单完整（resume 不丢条目）
    assert len(bad.calls) == bad_calls  # 失败 provider 未被再次调用


# ── Provider Swap（验收 4）─────────────────────────────────────────────

class _OtherProvider(MockProvider):
    """同接口第二个 provider（模拟 CosyVoice 等）：产物字节不同。"""

    def generate_audio(self, text, voice_identity, output_path):
        from pathlib import Path
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"other-provider:{voice_identity['voice_id']}".encode("utf-8"))
        return [{"text": text[:8], "offset": 0.0, "duration": 1.5}]


def test_provider_swap_changes_only_artifact(tmp_path):
    """验收 4：同一输入换 provider → 只改变 audio artifact；script 不变。"""
    ws1 = _module_ws(tmp_path / "a")
    ws2 = _module_ws(tmp_path / "b")
    before1 = _script_before(ws1)
    before2 = _script_before(ws2)

    r1 = run_audio(str(ws1), provider=MockProvider(), preset=_preset())
    r2 = run_audio(str(ws2), provider=_OtherProvider(), preset=_preset())
    assert r1["chapters"][0]["duration"] != r2["chapters"][0]["duration"]

    f1 = (ws1 / "audio" / "artifacts" / "chapter_ch_01.mp3").read_bytes()
    f2 = (ws2 / "audio" / "artifacts" / "chapter_ch_01.mp3").read_bytes()
    assert f1 != f2  # 产物不同
    assert before1 == before2 == _script_before(ws2)  # script 均未改


# ── A-016（M4-04）：audio_manifest 版本化 + boundaries 落盘 ─────────────

def test_run_audio_manifest_version_no_inflation(tmp_path):
    """全 skip 重跑 → 内容不变不虚增版本（防 timeline 假 stale，C-044 ④）。"""
    ws = _module_ws(tmp_path)
    from src.core.artifacts import ArtifactStore
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    store = ArtifactStore(str(ws))
    assert store.current_version("audio_manifest") == 1
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert store.current_version("audio_manifest") == 1  # 不虚增


def test_run_audio_regenerate_bumps_manifest_version(tmp_path):
    """resume 重生成章节 → audio_manifest v1→v2（timeline stale 锚点）。"""
    ws = _module_ws(tmp_path)
    from src.core.artifacts import ArtifactStore
    run_audio(str(ws), provider=_FlakyProvider(), preset=_preset())  # ch3 failed
    store = ArtifactStore(str(ws))
    assert store.current_version("audio_manifest") == 1
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert store.current_version("audio_manifest") == 2


def test_run_audio_writes_boundaries_per_chapter(tmp_path):
    """验收：boundary artifact 落盘（primary temporal source，C-044 ①）。"""
    ws = _module_ws(tmp_path)
    r = run_audio(str(ws), provider=MockProvider(), preset=_preset())
    for idx, ch in enumerate(r["chapters"], start=1):
        b = _boundaries(ws, ch["chapter_id"])
        assert b["boundary_version"] == "0.1"
        assert b["source"]["audio_artifact"].startswith("audio/artifacts/")
        assert b["source"]["voice_identity"]["voice_id"] == "zh-CN-XiaoxiaoNeural"
        assert b["segmentation"]["method"] == "boundary"
        seg = b["segments"][0]
        assert seg["segment_id"] == f"n_{idx:03d}"  # script 节点 id（稳定映射）
        assert seg["start"] == 0.0 and seg["end"] > 0


def test_run_audio_boundary_multi_node_segments(tmp_path):
    """多节点章节：每节点一句 → 逐句 boundary → 节点级 segments 顺序连续。"""
    ws = _module_ws(tmp_path)
    (ws / "planning" / "script.json").write_text(json.dumps({
        "script_id": "x", "sections": [{"section_id": "ch_01", "title": "t",
            "narration": [{"id": "n_001", "text": "第一句内容。", "target_seconds": 5},
                          {"id": "n_002", "text": "第二句内容。", "target_seconds": 5},
                          {"id": "n_003", "text": "第三句内容。", "target_seconds": 5}]}]},
        ensure_ascii=False), encoding="utf-8")
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    b = _boundaries(ws, "ch_01")
    assert b["segmentation"]["method"] == "boundary"
    assert [s["segment_id"] for s in b["segments"]] == ["n_001", "n_002", "n_003"]
    assert b["segments"][0]["end"] <= b["segments"][1]["start"]
    assert b["segments"][1]["end"] <= b["segments"][2]["start"]


class _MismatchedProvider(MockProvider):
    """boundaries 文本与节点不匹配（模拟 TTS 归一化差异）→ text_ratio 回退。"""

    def generate_audio(self, text, voice_identity, output_path):
        from pathlib import Path
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"x")
        duration = round(len(text) * 0.1, 2)
        return [{"text": "不匹配的边界文本", "offset": 0.0, "duration": duration}]


def test_run_audio_boundary_text_ratio_fallback(tmp_path):
    """boundary 无匹配节点 → 整章 text_ratio 回退并标记（不伪造精确时间）。"""
    ws = _module_ws(tmp_path)
    run_audio(str(ws), provider=_MismatchedProvider(), preset=_preset())
    b = _boundaries(ws, "ch_01")
    assert b["segmentation"]["method"] == "text_ratio"
    seg = b["segments"][0]
    assert seg["segment_id"] == "n_001" and seg["start"] == 0.0 and seg["end"] > 0


def test_run_audio_resume_writes_boundaries_for_retried(tmp_path):
    """failed 章 resume 重试 → 该章 boundaries 补齐；done 章文件保留。"""
    ws = _module_ws(tmp_path)
    run_audio(str(ws), provider=_FlakyProvider(), preset=_preset())  # ch3 failed
    assert not (ws / "audio" / "boundaries"
                / "chapter_ch_03.boundaries.json").exists()
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert (ws / "audio" / "boundaries"
            / "chapter_ch_03.boundaries.json").exists()
    assert (ws / "audio" / "boundaries"
            / "chapter_ch_01.boundaries.json").exists()


# ── workspace 集成 ─────────────────────────────────────────────────────

def test_workspace_run_audio(monkeypatch, tmp_path):
    """workspace.run_audio：checkpoint 门控 + preset 从 config 读取。"""
    from src.modules.script_pipeline import ScriptWorkspace
    from src.modules.script_pipeline.runner import ScriptPipelineRunner
    split = json.dumps({"title": "t", "chapters": [{"id": "ch_01", "title": "c",
        "nodes": [{"id": "n_001", "chapter_id": "ch_01", "purpose": "p",
                   "narration_text": "x", "duration_sec": 8}]}]}, ensure_ascii=False)
    hook = json.dumps({"hooks": [{"node_id": "n_001", "hook": "h", "payoff": "p"}]},
                      ensure_ascii=False)
    shot = json.dumps({"shots": []}, ensure_ascii=False)

    class Rec:
        def __init__(self):
            self.prompts = []

        def chat(self, *, messages, system, max_tokens):
            self.prompts.append(messages[0]["content"])
            return [split, hook, shot].pop(0) if self.prompts else split

    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: Rec())
    src = tmp_path / "in.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(str(src))
    r = ws.run_audio(provider=MockProvider())
    assert r["ok"] and len(r["chapters"]) == 1
    cp = _read(tmp_path / "runtime" / "checkpoint.json")["stages"]["audio_generate"]
    assert cp == {"ch_01": "done"}
