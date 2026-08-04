"""AudioManifest 契约测试 — M4-03（C-043）：音频产物清单 schema 冻结。"""

import pytest
from pydantic import ValidationError

from src.models.audio_manifest import AudioManifest


def _manifest(**overrides) -> dict:
    data = {
        "audio_manifest_version": "1.0",
        "source_context": {"script_version": 3, "preset_id": "technical_explainer"},
        "voice_identity": {"voice_id": "zh-CN-XiaoxiaoNeural", "provider": "edge_tts"},
        "chapters": [{
            "chapter_id": "ch_01",
            "narration_ref": "script/ch_01",
            "audio_artifact": "audio/chapter_ch_01.wav",
            "duration": 43.2,
        }],
    }
    data.update(overrides)
    return data


def test_manifest_roundtrip():
    m = AudioManifest.model_validate(_manifest())
    assert m.audio_manifest_version == "1.0"
    assert m.source_context.script_version == 3
    assert m.source_context.preset_id == "technical_explainer"
    assert m.voice_identity.voice_id == "zh-CN-XiaoxiaoNeural"
    assert m.voice_identity.provider == "edge_tts"
    ch = m.chapters[0]
    assert ch.chapter_id == "ch_01"
    assert ch.narration_ref == "script/ch_01"
    assert ch.audio_artifact == "audio/chapter_ch_01.wav"
    assert ch.duration == 43.2


def test_manifest_rejects_unknown_field():
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(_manifest(extra="x"))


def test_manifest_rejects_unknown_chapter_field():
    data = _manifest()
    data["chapters"][0]["voice_style"] = "warm"  # 禁止第二事实源（C-043）
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(data)


def test_manifest_requires_voice_identity():
    data = _manifest()
    del data["voice_identity"]
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(data)


def test_manifest_requires_source_context():
    data = _manifest()
    del data["source_context"]
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(data)


def test_manifest_requires_chapters_nonempty():
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(_manifest(chapters=[]))


def test_manifest_version_fixed():
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(_manifest(audio_manifest_version="2.0"))


def test_manifest_rejects_bad_preset_id():
    data = _manifest()
    data["source_context"]["preset_id"] = "Technical-Explainer"
    with pytest.raises(ValidationError):
        AudioManifest.model_validate(data)
