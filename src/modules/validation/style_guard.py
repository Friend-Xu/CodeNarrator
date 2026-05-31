"""Style Guard — L1 rule-based checks for narration quality."""
from src.models.script import Script

# Forbidden formal/书面 words
BANNED_WORDS = [
    "综上所述", "显著地", "进行", "基于", "该", "其", "上述", "笔者",
    "首先", "其次", "最后", "总结一下", "总而言之",
    "说白了", "本质上", "底层逻辑", "一句话总结",
]

# Fake empathy patterns
FAKE_EMPATHY = [
    "我知道你最近肯定", "你是不是也有这种感觉",
    "你的感受是被看见的", "我理解你",
]

# Self-aggrandizing patterns
SELF_WEIGHT = [
    "接下来我说的可能会颠覆", "这一段你一定要听完",
    "我必须很认真地说", "请务必看到最后",
]

# Required persona markers (at least some should be present)
PERSONA_MARKERS = ["你", "咱们", "老徐"]


def check_script(script: Script) -> dict:
    """Run L1 rule-based checks on narration script.

    Returns {passed, score, issues, warnings}.
    """
    issues = []
    warnings = []
    score = 0  # penalty score, higher = worse

    all_text = " ".join(n.text for sec in script.sections for n in sec.narration)
    narrations = [n for sec in script.sections for n in sec.narration]

    if not narrations:
        return {"passed": True, "score": 0, "issues": [], "warnings": []}

    # 1. Banned words
    for word in BANNED_WORDS:
        if word in all_text:
            issues.append(f"禁止词: '{word}'")
            score += 10

    # 2. Fake empathy
    for pattern in FAKE_EMPATHY:
        if pattern in all_text:
            issues.append(f"假共情: '{pattern}'")
            score += 15

    # 3. Self-aggrandizing
    for pattern in SELF_WEIGHT:
        if pattern in all_text:
            issues.append(f"自我标榜: '{pattern}'")
            score += 15

    # 4. Persona marker presence
    markers_found = [m for m in PERSONA_MARKERS if m in all_text]
    if not markers_found:
        warnings.append("缺少人设标记词（你/咱们/老徐）")

    # 5. Sentence length check
    long_sentences = [n for n in narrations if len(n.text) > 40]
    if long_sentences:
        examples = [f"'{n.text[:30]}...'" for n in long_sentences[:3]]
        warnings.append(f"{len(long_sentences)}句超过40字: {', '.join(examples)}")

    # 6. Hook check: first narration of each section should have ? or !
    sections = script.sections
    hookless = []
    for sec in sections:
        if sec.narration:
            first = sec.narration[0].text
            if "?" not in first and "！" not in first and "?" not in first:
                hookless.append(sec.title[:20])
    if hookless:
        warnings.append(f"{len(hookless)}章首句无钩子: {', '.join(hookless[:3])}")

    # 7. Stacked parallelism: 3+ consecutive sentences with same first 2 chars
    for i in range(len(narrations) - 2):
        if (narrations[i].text[:2] == narrations[i+1].text[:2] == narrations[i+2].text[:2]
                and len(narrations[i].text[:2].strip()) >= 2):
            warnings.append(f"排比堆叠: '...{narrations[i].text[:20]}...'")

    return {
        "passed": score < 30 and len(issues) == 0,
        "score": score,
        "issues": issues,
        "warnings": warnings,
    }
