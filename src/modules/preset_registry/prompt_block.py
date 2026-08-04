"""Preset → Prompt 指令块（prompt 构造层，C-039 §7 文案派生）。

每个消费方只渲染自己需要的字段（A-010 §3/§4 消费映射）：
splitter → narrative_direction；hook → hook_strategy；
shot → layout + motion_language；enrich → color_system + illustration_style + typography。
"""

_LABELS = {
    # narrative_direction
    "audience_level": {
        "beginner": "初学者（少用术语，遇到术语即解释）",
        "intermediate": "中级（术语适度使用，关键概念仍解释）",
        "advanced": "高级（术语直接使用，不解释基础概念）",
    },
    "tone": {
        "clear": "清晰平实", "warm": "亲切温和", "energetic": "活力充沛",
        "calm": "沉稳冷静", "playful": "轻松幽默", "authoritative": "权威专业",
    },
    "pacing": {
        "slow": "慢节奏（每个点讲透再推进）", "medium": "中速推进",
        "fast": "快节奏（信息推进快，不恋战）",
    },
    "hook_strategy": {
        "problem_first": "痛点开场（“你有没有遇到过…”）",
        "question_first": "悬念提问开场（“为什么…”）",
        "contrast_first": "反常识开场（“很多人以为…其实…”）",
        "story_first": "故事开场（从一个具体场景/案例切入）",
        "none": "不强制开场钩子（第一句直接讲核心事实）",
    },
    "information_density": {
        "low": "低密度（一次只讲一个点）", "medium": "中密度（要点适度并行）",
        "high": "高密度（多要点并行，信息量大）",
    },
    "sentence_style": {
        "short": "短句为主（一句一个意思）", "medium": "长短句混合",
        "long": "长句为主（书面感较强）",
    },
    "example_frequency": {
        "low": "少示例（点到为止）", "medium": "适度示例", "high": "每点必配示例",
    },
    "analogy": {True: "使用类比/比喻帮助理解", False: "直述为主，少用类比"},
    # visual_direction
    "layout": {
        "split": "分屏/并置构图优先", "fullscreen": "全屏大画面优先",
        "card": "卡片式模块化布局优先",
    },
    "motion_language": {
        "static": "静态为主（少动效）", "subtle": "轻动效（柔和过渡）",
        "dynamic": "动态感强（明显动效）",
    },
    "color_system": {
        "light": "浅色（明亮底、深色文字）", "dark": "深色（深底、浅色文字）",
        "vivid": "高饱和（鲜明强调色）",
    },
    "typography": {
        "system": "系统字体", "serif": "衬线（书卷感）", "mono": "等宽（代码感）",
    },
    "illustration_style": {
        "diagram": "图示/图表优先", "screenshot": "截图/实拍优先",
        "flow": "流程图优先", "abstract": "抽象图形/大留白",
    },
}

SCOPES = ("splitter", "hook", "shot", "enrich")


def _label(field: str, value) -> str:
    if field in _LABELS and value in _LABELS[field]:
        return _LABELS[field][value]
    return str(value)


def render_direction(preset: dict, scope: str) -> str:
    """渲染指定消费方的 prompt 指令块；preset 缺失 → 未指定占位。"""
    if scope not in SCOPES:
        raise ValueError(f"未知消费方 scope: {scope!r}（{' | '.join(SCOPES)}）")
    if not preset:
        return "（未指定预设，按通用默认风格）"
    n = preset.get("narrative_direction", {})
    v = preset.get("visual_direction", {})
    if scope == "splitter":
        lines = [
            f"- 受众水平: {_label('audience_level', n.get('audience_level'))}",
            f"- 语气: {_label('tone', n.get('tone'))}",
            f"- 节奏: {_label('pacing', n.get('pacing'))}",
            f"- 信息密度: {_label('information_density', n.get('information_density'))}",
            f"- 句式: {_label('sentence_style', n.get('sentence_style'))}",
            f"- 类比: {_label('analogy', n.get('analogy'))}",
            f"- 示例频率: {_label('example_frequency', n.get('example_frequency'))}",
        ]
        return "## 创作方向（用户预设，优先于上方通用规则）\n\n" + "\n".join(lines)
    if scope == "hook":
        return ("## 钩子策略（用户预设，优先于上方默认规则）\n\n"
                f"- 开场钩子: {_label('hook_strategy', n.get('hook_strategy'))}\n"
                "- 其余节点钩子节奏按上方默认规则")
    if scope == "enrich":
        return ("## 视觉方向（用户预设，优先于上方默认规则）\n\n"
                f"- 配色系统: {_label('color_system', v.get('color_system'))}\n"
                f"- 图示风格: {_label('illustration_style', v.get('illustration_style'))}\n"
                f"- 字体: {_label('typography', v.get('typography'))}")
    return ("## 画面风格（用户预设，优先于上方默认规则）\n\n"
            f"- 构图倾向: {_label('layout', v.get('layout'))}\n"
            f"- 动效倾向: {_label('motion_language', v.get('motion_language'))}")
