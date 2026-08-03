"""Tests for visual device models and device registry."""

import pytest
from src.models.visual_device import (
    HookDevice, StatementDevice, CompareDevice, StepsDevice,
    CodeDevice, DiagramDevice, ListDevice, StatDevice,
    PayoffDevice, ScreenshotDevice,
    WarningDevice, DiffDevice, TimelineDevice, TerminalDevice,
    KeyComboDevice, TakeawayDevice,
    RadarDevice, BarDevice, GaugeDevice,
    DEVICE_REGISTRY, render_device,
)


# ── Existing devices ────────────────────────────────────────────────────────

class TestHookDevice:
    def test_renders_headline(self):
        d = HookDevice(headline="Hello", hook_type="question")
        html = d.render()
        assert "Hello" in html
        assert "step-content" in html

    def test_highlights_accent_words(self):
        d = HookDevice(headline="Hello World", hook_type="pain_point",
                       accent_words=["World"])
        html = d.render()
        assert "highlight" in html
        assert "pulse-accent" in html

    def test_renders_body_when_provided(self):
        d = HookDevice(headline="H", hook_type="stat", body="Extra info")
        html = d.render()
        assert "Extra info" in html
        assert "step-body" in html


class TestStatementDevice:
    def test_renders_headline_and_body(self):
        d = StatementDevice(headline="Point", body="Details")
        html = d.render()
        assert "Point" in html
        assert "Details" in html

    def test_falls_back_to_step_title(self):
        d = StatementDevice(headline="Main")
        html = d.render("Fallback")
        assert "Main" in html


class TestCompareDevice:
    def test_renders_compare_cards(self):
        d = CompareDevice(left_title="Before", left_content="old stuff",
                          right_title="After", right_content="new stuff")
        html = d.render()
        assert "compare-card before" in html
        assert "compare-card after" in html
        assert "c-icon" in html

    def test_renders_icons(self):
        d = CompareDevice(left_title="B", left_content="x",
                          right_title="A", right_content="y")
        html = d.render()
        assert "?" in html
        assert "✓" in html


class TestStepsDevice:
    def test_renders_all_steps(self):
        d = StepsDevice(items=[
            StepsDevice.StepItem(title="One"),
            StepsDevice.StepItem(title="Two"),
        ], current=0)
        html = d.render()
        assert "One" in html
        assert "Two" in html

    def test_marks_current_step(self):
        d = StepsDevice(items=[
            StepsDevice.StepItem(title="S1"),
            StepsDevice.StepItem(title="S2"),
        ], current=1)
        html = d.render()
        assert "current" in html
        assert "done" in html


class TestCodeDevice:
    def test_renders_code_text(self):
        d = CodeDevice(headline="Config", code_text="key = value",
                       highlight_lines=[1])
        html = d.render()
        assert "key = value" in html
        assert "code-block" in html

    def test_highlights_specified_lines(self):
        d = CodeDevice(headline="C", code_text="line1\nline2\nline3",
                       highlight_lines=[2])
        html = d.render()
        assert "highlight" in html
        assert "glow" in html

    def test_shows_language_badge(self):
        d = CodeDevice(headline="C", code_text="x=1", language="python")
        html = d.render()
        assert "code-lang" in html
        assert "python" in html

    def test_no_language_badge_when_empty(self):
        d = CodeDevice(headline="C", code_text="x=1")
        html = d.render()
        assert "code-lang" not in html


class TestDiagramDevice:
    def test_renders_nodes(self):
        d = DiagramDevice(headline="Flow", nodes=[
            DiagramDevice.DiagramNode(label="A", state="done"),
            DiagramDevice.DiagramNode(label="B", state="current"),
        ])
        html = d.render()
        assert "A" in html
        assert "B" in html
        assert "flow-node done" in html
        assert "flow-node current" in html

    def test_supports_vertical_layout(self):
        d = DiagramDevice(headline="V", nodes=[
            DiagramDevice.DiagramNode(label="X"),
        ], layout="vertical")
        html = d.render()
        assert "flex-direction: column" in html


class TestListDevice:
    def test_sequential_reveal(self):
        d = ListDevice(items=[
            ListDevice.ListItem(text="Item 1"),
            ListDevice.ListItem(text="Item 2"),
        ], reveal="sequential")
        html = d.render()
        assert "Item 1" in html
        assert "stagger-fade" in html

    def test_simultaneous_reveal(self):
        d = ListDevice(items=[ListDevice.ListItem(text="X")],
                       reveal="simultaneous")
        html = d.render()
        assert "fade-up" in html


class TestStatDevice:
    def test_renders_value_and_label(self):
        d = StatDevice(value="92%", label="Accuracy")
        html = d.render()
        assert "92%" in html
        assert "Accuracy" in html
        assert "stat-badge" in html

    def test_up_trend_gets_good_class(self):
        d = StatDevice(value="10x", label="Speed", trend="up")
        html = d.render()
        assert "good" in html

    def test_down_trend_gets_bad_class(self):
        d = StatDevice(value="5%", label="Error", trend="down")
        html = d.render()
        assert "bad" in html


class TestPayoffDevice:
    def test_renders_headline_and_items(self):
        d = PayoffDevice(headline="Summary", items=[
            PayoffDevice.PayoffItem(text="Takeaway 1"),
        ])
        html = d.render()
        assert "Summary" in html
        assert "Takeaway 1" in html


class TestScreenshotDevice:
    def test_renders_placeholder_when_no_image(self):
        d = ScreenshotDevice(description="A screenshot")
        html = d.render()
        assert "A screenshot" in html
        assert "asset-placeholder" in html

    def test_renders_image_when_path_provided(self):
        d = ScreenshotDevice(description="Img", image_path="assets/img.png")
        html = d.render()
        assert '<img' in html


# ── New devices ─────────────────────────────────────────────────────────────

class TestWarningDevice:
    def test_renders_all_levels(self):
        for level in ["danger", "warn", "info"]:
            d = WarningDevice(level=level, title="T", body="B")
            html = d.render()
            assert f"warning {level}" in html

    def test_renders_icon_and_title(self):
        d = WarningDevice(level="warn", title="Warning Title", body="Body text")
        html = d.render()
        assert "w-icon" in html
        assert "Warning Title" in html
        assert "Body text" in html

    def test_uses_custom_icon(self):
        d = WarningDevice(level="info", title="T", body="B", icon="🔥")
        html = d.render()
        assert "🔥" in html

    def test_defaults_to_warn_level(self):
        d = WarningDevice(title="T", body="B")
        html = d.render()
        assert "warning warn" in html


class TestDiffDevice:
    def test_renders_file_header(self):
        d = DiffDevice(headline="Changed", file_path="config.json", lines=[])
        html = d.render()
        assert "diff-head" in html
        assert "config.json" in html

    def test_no_header_when_path_empty(self):
        d = DiffDevice(headline="C", file_path="", lines=[])
        html = d.render()
        assert "diff-head" not in html

    def test_renders_all_line_types(self):
        d = DiffDevice(headline="Diff", lines=[
            DiffDevice.DiffLine(type="ctx", text="context"),
            DiffDevice.DiffLine(type="add", text="added"),
            DiffDevice.DiffLine(type="del", text="removed"),
        ])
        html = d.render()
        assert "diff-line ctx" in html
        assert "diff-line add" in html
        assert "diff-line del" in html


class TestTimelineDevice:
    def test_renders_all_states(self):
        d = TimelineDevice(headline="Steps", items=[
            TimelineDevice.TimelineItem(label="A", state="done"),
            TimelineDevice.TimelineItem(label="B", state="current"),
            TimelineDevice.TimelineItem(label="C", state="pending"),
        ])
        html = d.render()
        assert "timeline-h" in html
        assert "t-dot done" in html
        assert "t-dot current" in html
        assert "timeline-dot" in html
        assert "timeline-dot-current" in html

    def test_renders_labels(self):
        d = TimelineDevice(headline="T", items=[
            TimelineDevice.TimelineItem(label="Step 1", sub="subtitle"),
        ])
        html = d.render()
        assert "Step 1" in html
        assert "subtitle" in html


class TestTerminalDevice:
    def test_renders_all_line_types(self):
        d = TerminalDevice(headline="Term", lines=[
            TerminalDevice.TerminalLine(text="ls -la", type="prompt"),
            TerminalDevice.TerminalLine(text="file.txt", type="output"),
            TerminalDevice.TerminalLine(text="# comment", type="comment"),
        ])
        html = d.render()
        assert "terminal" in html
        assert "t-prompt" in html
        assert "t-output" in html
        assert "t-dim" in html

    def test_prompt_lines_have_dollar_sign(self):
        d = TerminalDevice(headline="T", lines=[
            TerminalDevice.TerminalLine(text="pwd", type="prompt"),
        ])
        html = d.render()
        assert "$ pwd" in html


class TestKeyComboDevice:
    def test_renders_keys_with_plus(self):
        d = KeyComboDevice(headline="Shortcuts", combos=[
            KeyComboDevice.KeyCombo(keys=["Ctrl", "C"], description="Copy"),
        ])
        html = d.render()
        assert "key-combo" in html
        assert "key" in html
        assert "Ctrl" in html
        assert "C" in html
        assert "Copy" in html

    def test_multiple_combos(self):
        d = KeyComboDevice(headline="S", combos=[
            KeyComboDevice.KeyCombo(keys=["A"], description="First"),
            KeyComboDevice.KeyCombo(keys=["B"], description="Second"),
        ])
        html = d.render()
        assert "First" in html
        assert "Second" in html


class TestTakeawayDevice:
    def test_renders_strong_tags(self):
        d = TakeawayDevice(text="<strong>Key:</strong> message")
        html = d.render()
        assert "takeaway" in html
        assert "<strong>Key:</strong>" in html

    def test_renders_plain_text(self):
        d = TakeawayDevice(text="Simple message")
        html = d.render()
        assert "Simple message" in html


# ── Chart devices ────────────────────────────────────────────────────────────

class TestRadarDevice:
    def test_renders_echarts_container(self):
        d = RadarDevice(headline="Radar", dimensions=["A", "B", "C"], items=[
            RadarDevice.RadarItem(name="X", values=[50, 60, 70]),
            RadarDevice.RadarItem(name="Y", values=[80, 40, 90]),
        ])
        html = d.render()
        assert "data-echarts" in html
        assert "echarts-chart" in html
        assert "chart-inner" in html
        assert "Radar" in html

    def test_echo_option_contains_radar_type(self):
        d = RadarDevice(headline="R", dimensions=["D1"], items=[
            RadarDevice.RadarItem(name="Z", values=[50]),
        ])
        html = d.render()
        assert "radar" in html  # ECharts option has radar key


class TestBarDevice:
    def test_renders_bar_container(self):
        d = BarDevice(headline="Bars", categories=["A", "B"], series_list=[
            BarDevice.BarSeries(name="S1", values=[10, 20]),
        ])
        html = d.render()
        assert "data-echarts" in html
        assert "Bars" in html

    def test_horizontal_mode(self):
        d = BarDevice(headline="H", categories=["A"], series_list=[
            BarDevice.BarSeries(name="S", values=[1]),
        ], direction="horizontal")
        html = d.render()
        assert "data-echarts" in html

    def test_subtitle_rendered(self):
        d = BarDevice(headline="B", categories=["A"], series_list=[
            BarDevice.BarSeries(name="S", values=[1]),
        ], subtitle="This is a note")
        html = d.render()
        assert "This is a note" in html


class TestGaugeDevice:
    def test_renders_gauge_container(self):
        d = GaugeDevice(headline="Score", value=85.5)
        html = d.render()
        assert "data-echarts" in html
        assert "Score" in html

    def test_gauge_value_animation_enabled(self):
        d = GaugeDevice(headline="G", value=42)
        import json
        html = d.render()
        # Extract the option JSON
        start = html.find("data-echarts='") + len("data-echarts='")
        end = html.find("'", start)
        opt = json.loads(html[start:end])
        assert opt["series"][0]["detail"]["valueAnimation"] is True


# ── Device Registry ──────────────────────────────────────────────────────────

class TestDeviceRegistry:
    def test_all_nineteen_devices_registered(self):
        expected = [
            "hook", "statement", "compare", "steps", "code",
            "diagram", "list", "stat", "payoff", "screenshot",
            "warning", "diff", "timeline", "terminal", "key_combo", "takeaway",
            "radar", "bar", "gauge",
        ]
        for name in expected:
            assert name in DEVICE_REGISTRY, f"{name} missing from registry"
        assert len(DEVICE_REGISTRY) == 19

    def test_render_device_returns_html_for_all_types(self):
        for dtype in DEVICE_REGISTRY:
            html = render_device(dtype, {}, "Test Title")
            assert len(html) > 0
            assert isinstance(html, str)

    def test_render_device_unknown_type_falls_back(self):
        html = render_device("nonexistent", {}, "Fallback")
        assert "Fallback" in html

    def test_render_device_invalid_data_falls_back(self):
        html = render_device("stat", {"value": None}, "Fallback")
        assert "Fallback" in html
