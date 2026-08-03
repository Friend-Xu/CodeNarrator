"""Tests for instruction guard — 拦截 LLM 指令语泄漏到观众画面。"""

from src.utils.instruction_guard import (
    looks_like_instruction,
    sanitize_headline,
)


class TestLooksLikeInstruction:
    def test_verb_started_instructions(self):
        for text in [
            "给出完整配置示例",
            "概括文章核心内容和成果预期",
            "强调不要覆盖现有配置",
            "说明限制：本地路由开启后无法切换",
            "分析原因和解决方案",
            "解释原因和修复方法",
            "回顾全文要点，鼓励实践",
            "澄清误解和给出修复方法",
        ]:
            assert looks_like_instruction(text), text

    def test_shot_plan_layout_descriptions(self):
        for text in [
            "表格信息图：六行六列——模式名、CLI参数",
            "屏幕截图：显示managed-settings.json文件",
            "分屏动画：左侧Dont Ask，右侧Bypass",
            "键盘示意图：标注Shift+Tab和Alt+M键位",
            "动画流程图：从左到右三个层级",
            "决策树：从根节点“需要执行Shell命令？”开始",
        ]:
            assert looks_like_instruction(text), text

    def test_hook_style_openers(self):
        for text in [
            "用用户痛点开场，快速建立共鸣",
            "用对比表格引入六种模式",
        ]:
            assert looks_like_instruction(text), text

    def test_audience_headlines_pass(self):
        for text in [
            "5 层配置，谁说了算？",
            "默认模式：读文件放行，写操作每次确认",
            "读完这篇，你将掌握 6 种模式的全部秘密",
            "三行配置，Auto 模式立刻生效",
            "六种权限模式分别是 Default、Accept Edits、Plan",
            "Auto 模式的三层分类器架构为什么安全",
            "决策树：三个分支怎么走",
            "对比图：两种方案的取舍",
            "你是否遇到过这样的困扰：Claude Code 每次要读个文件",
        ]:
            assert not looks_like_instruction(text), text

    def test_empty_and_short(self):
        assert not looks_like_instruction("")
        assert not looks_like_instruction("好的")


class TestSanitizeHeadline:
    def test_instruction_replaced_with_fallback(self):
        assert sanitize_headline("给出完整配置示例", "配置怎么改？") == "配置怎么改？"

    def test_clean_headline_kept(self):
        assert sanitize_headline("5 层配置，谁说了算？", "fallback") == "5 层配置，谁说了算？"

    def test_empty_headline_uses_fallback(self):
        assert sanitize_headline("", "fallback") == "fallback"
