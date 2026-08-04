"""M4-01 MVP：export_html 渲染器测试——script/scene/audio → 完整 HTML 讲解页。"""

from src.core.artifacts import ArtifactStore
from src.services.export_html import render_presentation


def _mk(tmp_path):
    return ArtifactStore(str(tmp_path / "ws"))


def _seed(store):
    store.write("material", {"title": "权限模式教程", "source": "https://example.com/doc.md",
                             "source_type": "url"}, )
    store.write("script", {"title": "权限模式教程", "chapters": [{
        "id": "c1", "title": "基础概念", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "Claude Code 提供六种权限模式",
                   "duration_sec": 8, "visual_hint": "卡片", "audio": {"artifact_id": "audio_n_001"}}]}]})
    store.write("scene", {"type": "statement", "purpose": "k", "body": [
        {"kind": "text", "content": "六种模式"}]})
    store.write("audio_n_001", {"step_id": "n_001", "expected_duration": 8.0,
                                "actual_duration": 7.0, "voice_id": "zh-CN-XiaoxiaoNeural"})
    store.write("final", {"title": "权限模式教程", "dependencies": []})


def test_render_presentation_full(tmp_path):
    store = _mk(tmp_path)
    _seed(store)
    html = render_presentation(store)
    assert "<!DOCTYPE html>" in html
    assert "权限模式教程" in html  # 标题
    assert "基础概念" in html  # 章节
    assert "Claude Code 提供六种权限模式" in html  # 旁白
    assert "audio_n_001_v1.mp3" in html  # 音频播放器
    assert "已导出 · final v1" in html  # 导出状态
    assert 'class="scene-wrap"' in html  # 场景渲染块


def test_render_presentation_without_script(tmp_path):
    store = _mk(tmp_path)
    try:
        render_presentation(store)
        assert False, "应抛 RuntimeError"
    except RuntimeError:
        pass


def test_render_presentation_without_final(tmp_path):
    store = _mk(tmp_path)
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "x", "duration_sec": 8, "visual_hint": ""}]}]})
    html = render_presentation(store)
    assert "创作中——尚未导出" in html  # 未导出降级展示
