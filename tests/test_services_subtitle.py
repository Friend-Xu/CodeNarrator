"""services/subtitle.py 单测 — audio-derived subtitle artifact（M2 Commit 4）。

验收冻结 Case：S-001 基础生成 / S-002 依赖正确性 / S-003 真实时间验证 /
S-004 Negative Test（字幕 ≠ Timeline）。C-026：subtitle generated_from audio。
"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import audio, subtitle
from src.services.audio import MockTTS
from src.services.subtitle import _srt_ts, render_srt


def _mk_script(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {
        "title": "t", "chapters": [{
            "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
            "steps": [{"id": "n_001",
                       "purpose": {"intent": "explain", "key_message": "k"},
                       "narration": "Claude Code 是一个 AI 编程工具",
                       "duration_sec": 8, "visual_hint": "卡片"}]}]})
    return store


def _mk_audio(tmp_path):
    store = _mk_script(tmp_path)
    audio.generate_audio(store, "n_001", tts=MockTTS())
    return store


# ── S-001 基础生成 ───────────────────────────────────────

def test_s001_basic_generation(tmp_path):
    store = _mk_audio(tmp_path)
    r = subtitle.generate_subtitle(store, "n_001")
    assert r["ok"] and r["artifact_id"] == "subtitle_n_001" and r["version"] == 1
    assert r["segment_count"] >= 1 and r["end"] > r["start"]

    doc = store.read("subtitle_n_001")
    assert doc["generated_from"] == [{"artifact": "audio_n_001", "version": 1}]  # C-026
    assert doc["content"]["format"] == "srt"
    assert doc["content"]["step_id"] == "n_001"
    # SRT 版本化文件存在
    assert (store.root / doc["content"]["path"]).exists()
    assert (store.root / "subtitle" / "subtitle_n_001_v1.srt").exists()
    # 分段编号从 1 连续
    idxs = [s["index"] for s in doc["content"]["segments"]]
    assert idxs == list(range(1, len(idxs) + 1))


def test_srt_rendering_format():
    srt = render_srt([{"index": 1, "text": "Claude Code", "offset": 0.0, "end": 1.5}])
    assert "00:00:00,000 --> 00:00:01,500" in srt
    assert srt.startswith("1\n")
    assert "Claude Code" in srt


def test_srt_ts_rounding():
    assert _srt_ts(0) == "00:00:00,000"
    assert _srt_ts(61.5) == "00:01:01,500"
    assert _srt_ts(3600.0) == "01:00:00,000"


# ── S-002 依赖正确性 ─────────────────────────────────────

def test_s002_audio_version_change_stales_subtitle(tmp_path):
    """audio v1 → v2：subtitle stale（generated_from audio 单跳），不是 script stale。"""
    store = _mk_audio(tmp_path)
    subtitle.generate_subtitle(store, "n_001")
    assert store.is_stale("subtitle_n_001") is False

    audio.generate_audio(store, "n_001", tts=MockTTS())  # audio v2（script 未变）
    assert store.is_stale("audio_n_001") is False  # audio 自身未失效
    assert store.is_stale("subtitle_n_001") is True  # 依赖边版本差 → subtitle stale

    subtitle.generate_subtitle(store, "n_001")  # 重生成恢复
    assert store.is_stale("subtitle_n_001") is False
    assert store.read("subtitle_n_001")["version"] == 2


def test_s002_script_change_does_not_directly_stale_subtitle(tmp_path):
    """单跳语义（C-010）：subtitle 依赖 audio 边；script 换代只使 audio stale，
    subtitle 不经 script 边直接失效（依赖沿 generated_from 链传播）。"""
    store = _mk_audio(tmp_path)
    subtitle.generate_subtitle(store, "n_001")

    from src.services import script
    script.apply_revision(store, "n_001", "narration", "改后的文案")
    assert store.is_stale("audio_n_001") is True
    assert store.is_stale("subtitle_n_001") is False  # 只看 audio 边
    # 依赖传播：script → audio → subtitle
    assert store.regeneration_plan("script") == ["audio_n_001", "subtitle_n_001"]


# ── S-003 真实时间验证 ───────────────────────────────────

def test_s003_subtitle_time_from_audio_boundaries_not_storyboard(tmp_path):
    """Expected 8s（storyboard）vs Actual 1.7s（MockTTS）：字幕必须 ≤ actual。"""
    store = _mk_script(tmp_path)
    audio.generate_audio(store, "n_001", tts=MockTTS())
    actual = store.read("audio_n_001")["content"]["actual_duration"]
    assert actual < 8.0  # 前提成立：TTS 实际时长 ≠ storyboard 预计

    subtitle.generate_subtitle(store, "n_001")
    doc = store.read("subtitle_n_001")
    last_end = max(s["end"] for s in doc["content"]["segments"])
    assert last_end <= actual  # 不能按 storyboard 8s 生成


# ── S-004 Negative Test：字幕 ≠ Timeline ─────────────────

def test_s004_no_timeline_semantics_files(tmp_path):
    """防未来开发者误解：不存在任何 Timeline 语义文件。"""
    store = _mk_audio(tmp_path)
    subtitle.generate_subtitle(store, "n_001")
    names = {p.name for p in store.root.rglob("*")}
    for forbidden in ("subtitle_timeline.json", "subtitle_track.json",
                      "subtitle_sync_graph.json"):
        assert forbidden not in names, f"出现 Timeline 语义文件: {forbidden}"


# ── 错误路径 + 投影 ──────────────────────────────────────

def test_subtitle_without_audio_rejected(tmp_path):
    store = _mk_script(tmp_path)
    with pytest.raises(RuntimeError, match="audio 不存在"):
        subtitle.generate_subtitle(store, "n_001")


def test_subtitle_without_boundaries_rejected(tmp_path):
    store = _mk_script(tmp_path)
    store.write("audio_n_001", {"step_id": "n_001", "word_boundaries": []})
    with pytest.raises(RuntimeError, match="无 word_boundaries"):
        subtitle.generate_subtitle(store, "n_001")


def test_subtitle_segments_projection(tmp_path):
    store = _mk_audio(tmp_path)
    subtitle.generate_subtitle(store, "n_001")
    segs = subtitle.subtitle_segments(store)
    assert len(segs) == 1
    s = segs[0]
    assert s["artifact_id"] == "subtitle_n_001" and s["step_id"] == "n_001"
    assert s["format"] == "srt" and s["segment_count"] >= 1
    assert s["path"].endswith(".srt") and s["end"] > s["start"]
