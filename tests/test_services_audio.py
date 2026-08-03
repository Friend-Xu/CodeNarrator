"""services/audio.py 单测 — script-to-audio artifact flow（M2 Commit 3）。

验证 Storyboard → Media Artifact 第一条生产链：
MockTTS（确定性）→ audio 资产（版本化 + generated_from script + step.audio 指针）。
"""

from src.core.artifacts import ArtifactStore
from src.services import audio
from src.services.audio import MockTTS, _duration_from_boundaries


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


def test_generate_audio_creates_artifact(tmp_path):
    store = _mk_script(tmp_path)
    r = audio.generate_audio(store, "n_001", tts=MockTTS())
    assert r["ok"] and r["artifact_id"] == "audio_n_001" and r["version"] == 1
    assert r["duration"] > 0

    doc = store.read("audio_n_001")
    assert doc["generated_from"] == [{"artifact": "script", "version": 1}]
    assert doc["content"]["expected_duration"] == 8.0  # Storyboard 预计
    assert doc["content"]["actual_duration"] == r["duration"]
    # 文件版本化命名
    assert (store.root / doc["content"]["path"]).exists()
    assert (store.root / "audio" / "audio_n_001_v1.mp3").exists()
    # step.audio 指针（不带版本，C-006）
    sc = store.read("script")
    assert sc["content"]["chapters"][0]["steps"][0]["audio"] == {"artifact_id": "audio_n_001"}


def test_regenerate_audio_bumps_version(tmp_path):
    store = _mk_script(tmp_path)
    audio.generate_audio(store, "n_001", tts=MockTTS())
    r = audio.generate_audio(store, "n_001", tts=MockTTS())
    assert r["version"] == 2
    assert (store.root / "audio" / "audio_n_001_v2.mp3").exists()


def test_revision_marks_audio_stale_then_regen(tmp_path):
    """Revision Cost 含 audio：script v+1 → audio stale → 重生成恢复。"""
    store = _mk_script(tmp_path)
    audio.generate_audio(store, "n_001", tts=MockTTS())
    assert store.is_stale("audio_n_001") is False

    from src.services import script
    v = script.apply_revision(store, "n_001", "narration", "改后的文案")
    assert v == 2
    assert store.is_stale("audio_n_001") is True  # generated_from script v1 ≠ v2

    audio.generate_audio(store, "n_001", tts=MockTTS())
    assert store.is_stale("audio_n_001") is False
    assert store.read("audio_n_001")["version"] == 2


def test_audio_segments_projection(tmp_path):
    store = _mk_script(tmp_path)
    audio.generate_audio(store, "n_001", tts=MockTTS())
    segs = audio.audio_segments(store)
    assert len(segs) == 1
    s = segs[0]
    assert s["step_id"] == "n_001" and s["expected"] == 8.0
    assert s["actual"] > 0 and s["path"].endswith(".mp3")


def test_duration_from_boundaries():
    assert _duration_from_boundaries([{"offset": 0, "duration": 5.0}]) == 5.0
    assert _duration_from_boundaries([{"offset": 1.0, "duration": 2.0},
                                      {"offset": 3.0, "duration": 3.0}]) == 6.0
