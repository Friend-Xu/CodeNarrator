"""Voice 创作决策（M3 Phase 2）— Voice Identity（Project 默认）+ Expression（Unit 覆盖）。

C-031 矩阵：Voice Identity = Project 级 System default（Brand/persona change 走
Proposal）；Voice Expression = Unit 级 System default（Emotion override 走 Proposal）。
单资产承载继承 + 覆盖（防碎资产）：voice_identity.json = {identity, expressions}。

- decision_origin="human"（C-030）：accept 即 Human 决策
- generate_audio 消费 identity.voice_id（默认 Xiaoxiao 保持不变）
"""

from src.core.artifacts import ArtifactStore

VOICE_IDENTITY_ARTIFACT = "voice_identity"

# Edge TTS 可用候选（Demo Moment：可感知的声音身份选择）
VOICE_CATALOG = [
    {"voice_id": "zh-CN-XiaoxiaoNeural", "persona": "温柔教学", "desc": "亲切细腻，适合讲解概念"},
    {"voice_id": "zh-CN-YunxiNeural", "persona": "专业讲解", "desc": "沉稳清晰，适合技术教程"},
    {"voice_id": "zh-CN-YunyangNeural", "persona": "新闻播报", "desc": "正式有力，适合发布场景"},
]

# Voice Expression 候选（Unit 覆盖，emotion 由 TTS 风格参数表达）
EXPRESSION_CATALOG = [
    {"emotion": "neutral", "desc": "平静默认"},
    {"emotion": "excited", "desc": "更有感染力"},
    {"emotion": "calm", "desc": "放慢强调"},
]

DEFAULT_VOICE_ID = "zh-CN-XiaoxiaoNeural"


def current_identity(store: ArtifactStore) -> dict | None:
    doc = store.read(VOICE_IDENTITY_ARTIFACT)
    return doc["content"] if doc else None


def voice_id_for(store: ArtifactStore, step_id: str | None = None) -> str:
    """generate_audio 消费入口：全局身份 + Unit 覆盖（expression 暂不改 voice_id）。"""
    content = current_identity(store)
    if not content:
        return DEFAULT_VOICE_ID
    return content.get("identity", {}).get("voice_id", DEFAULT_VOICE_ID)


def propose_voice_identity(store: ArtifactStore) -> list[dict]:
    """候选清单（只读，不落盘）——3 个声音身份供选择。"""
    return list(VOICE_CATALOG)


def apply_voice_identity(store: ArtifactStore, voice_id: str) -> int:
    """Human accept → voice_identity 资产（identity 生效；expressions 保留）。"""
    entry = next((v for v in VOICE_CATALOG if v["voice_id"] == voice_id), None)
    if entry is None:
        raise ValueError(f"未知 voice: {voice_id}")
    doc = store.read(VOICE_IDENTITY_ARTIFACT)
    expressions = doc["content"].get("expressions", {}) if doc else {}
    version = store.write(
        VOICE_IDENTITY_ARTIFACT,
        {"identity": {"voice_id": entry["voice_id"], "persona": entry["persona"]},
         "expressions": expressions})
    return version


def propose_voice_expression(store: ArtifactStore, step_id: str) -> list[dict]:
    """Unit 情绪覆盖候选（只读）——须已有 identity（继承存在）。"""
    if not current_identity(store):
        raise RuntimeError("voice_identity 未确认，先 propose/accept voice identity")
    return list(EXPRESSION_CATALOG)


def apply_voice_expression(store: ArtifactStore, step_id: str, emotion: str) -> int:
    """Human accept → expressions[step_id] 覆盖（identity 资产 v+1）。"""
    entry = next((e for e in EXPRESSION_CATALOG if e["emotion"] == emotion), None)
    if entry is None:
        raise ValueError(f"未知 emotion: {emotion}")
    content = dict(current_identity(store))
    expressions = dict(content.get("expressions", {}))
    expressions[step_id] = {"emotion": emotion}
    content["expressions"] = expressions
    return store.write(VOICE_IDENTITY_ARTIFACT, content)
