"""视觉设备模型 — 声明式内容富集的核心抽象。

每种设备用 data-gsap 属性声明动画意图，renderStep() 的 GSAP 引擎
扫描这些属性并执行对应动画。`<script>` 标签不执行问题由此解决。
"""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


# ── 叙事类设备 ──────────────────────────────────────────────────────────────

class HookDevice(BaseModel):
    """开场钩子 — 标题从下方淡入，关键词脉冲放大"""

    device_type: Literal["hook"] = "hook"
    headline: str = Field(description="钩子主文案")
    hook_type: Literal["pain_point", "surprising", "stat", "question"] = Field(
        description="钩子类型"
    )
    accent_words: list[str] = Field(default_factory=list)
    body: str = Field(default="")

    def render(self, step_title: str = "") -> str:
        words = self.headline
        for w in self.accent_words:
            words = words.replace(
                w, f'<span class="highlight" data-gsap="pulse-accent">{w}</span>'
            )
        body_html = (
            f'<div class="step-body" data-gsap="fade-up" data-gsap-delay="0.4">'
            f'{self.body}</div>'
            if self.body else ""
        )
        return (
            '<div class="step-content">'
            f'<div class="step-title" style="font-size:72px;line-height:1.2;" '
            f'data-gsap="fade-up">{words}</div>'
            f'{body_html}'
            "</div>"
        )


class StatementDevice(BaseModel):
    """观点陈述 — 标题从下方淡入"""

    device_type: Literal["statement"] = "statement"
    headline: str = Field(description="核心观点")
    body: str = Field(default="")
    accent_words: list[str] = Field(default_factory=list)

    def render(self, step_title: str = "") -> str:
        words = self.headline
        for w in self.accent_words:
            words = words.replace(w, f'<span class="highlight">{w}</span>')
        body_html = (
            f'<div class="step-body" data-gsap="fade-up" data-gsap-delay="0.3">'
            f'{self.body}</div>'
            if self.body else ""
        )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{words}</div>'
            f'{body_html}'
            "</div>"
        )


class CompareDevice(BaseModel):
    """前后对比 — 左右盒子从两侧滑入"""

    device_type: Literal["compare"] = "compare"
    left_title: str = Field(description="左侧标签")
    left_content: str = Field(description="左侧内容")
    right_title: str = Field(description="右侧标签")
    right_content: str = Field(description="右侧内容")

    def render(self, step_title: str = "") -> str:
        title = step_title or self.left_title + " vs " + self.right_title
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            '<div class="compare-row" data-gsap="fade-up">'
            f'<div class="compare-card before" data-gsap="slide-left">'
            f'<div class="c-icon">?</div>'
            f'<div class="c-title" style="color:var(--danger)">{self.left_title}</div>'
            f'<div class="c-list">{self.left_content}</div></div>'
            '<div class="compare-arrow" data-gsap="fade-up" data-gsap-delay="0.3">→</div>'
            f'<div class="compare-card after" data-gsap="slide-right">'
            f'<div class="c-icon">✓</div>'
            f'<div class="c-title" style="color:var(--safe)">{self.right_title}</div>'
            f'<div class="c-list">{self.right_content}</div></div>'
            "</div></div>"
        )


class StepsDevice(BaseModel):
    """步骤流程 — 当前节点呼吸闪烁，已完成节点对勾弹出"""

    device_type: Literal["steps"] = "steps"

    class StepItem(BaseModel):
        title: str = ""
        description: str = ""

    items: list[StepItem] = Field(description="步骤列表")
    current: int = Field(default=0, description="当前步骤索引（0-based）")

    def render(self, step_title: str = "") -> str:
        nodes = []
        for i, item in enumerate(self.items):
            if i < self.current:
                state = "done"
                anim = "check-pop"
            elif i == self.current:
                state = "current"
                anim = "pulse"
            else:
                state = "pending"
                anim = ""
            attr = f' data-gsap="{anim}"' if anim else ""
            nodes.append(
                f'<div class="flow-node {state}"{attr}>{item.title}</div>'
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title">{step_title or f"第{self.current + 1}步"}</div>'
            '<div class="flow-steps">'
            + "".join(nodes) +
            "</div></div>"
        )


class ListDevice(BaseModel):
    """要点列表 — 逐条 stagger 淡入"""

    device_type: Literal["list"] = "list"

    class ListItem(BaseModel):
        text: str = ""

    items: list[ListItem] = Field(description="列表项")
    reveal: Literal["sequential", "simultaneous"] = "sequential"

    def render(self, step_title: str = "") -> str:
        item_html = ""
        delay = 0.0
        for item in self.items:
            anim = "stagger-fade" if self.reveal == "sequential" else "fade-up"
            d = f' data-gsap-delay="{delay:.1f}"' if delay > 0 else ""
            item_html += (
                f'<div class="goal-item" data-gsap="{anim}"{d}>'
                f'<span>{item.text}</span></div>'
            )
            delay += 0.4
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{step_title}</div>'
            f'{item_html}'
            "</div>"
        )


class PayoffDevice(BaseModel):
    """章节总结 — 逐条弹出缩放回弹"""

    device_type: Literal["payoff"] = "payoff"

    class PayoffItem(BaseModel):
        text: str = ""

    headline: str = Field(description="总结标题")
    items: list[PayoffItem] = Field(default_factory=list)

    def render(self, step_title: str = "") -> str:
        items_html = ""
        for i, item in enumerate(self.items):
            d = f' data-gsap-delay="{0.25 * i:.2f}"' if i > 0 else ""
            items_html += (
                f'<div class="goal-item" data-gsap="stagger-pop"{d}>'
                f'<span>{item.text}</span></div>'
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title" style="font-size:64px;" data-gsap="fade-up">'
            f'{step_title or self.headline}</div>'
            f'{items_html}'
            "</div>"
        )


# ── 数据/代码类设备 ────────────────────────────────────────────────────────

class CodeDevice(BaseModel):
    """代码高亮 — 高亮行短暂发光"""

    device_type: Literal["code"] = "code"
    headline: str = Field(default="", description="代码用途标题")
    code_text: str = Field(description="代码内容")
    highlight_lines: list[int] = Field(default_factory=list, description="高亮行号（1-based）")
    language: str = Field(default="")

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        lines = self.code_text.split("\n")
        code_html = ""
        for i, line in enumerate(lines):
            ln = i + 1
            if ln in self.highlight_lines:
                cls = "highlight"
                anim = ' data-gsap="glow"'
            else:
                cls = "dim"
                anim = ""
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            code_html += f'<span class="{cls}"{anim}>{safe}</span>\n'
        lang_badge = (
            f'<span class="code-lang">{self.language}</span>'
            if self.language else ""
        )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'<div class="code-block" data-gsap="fade-up">{lang_badge}<pre><code>'
            f'{code_html}'
            "</code></pre></div></div>"
        )


class DiagramDevice(BaseModel):
    """架构/流程图 — 节点依次从透明放大出现"""

    device_type: Literal["diagram"] = "diagram"

    class DiagramNode(BaseModel):
        label: str = ""
        state: Literal["done", "current", "pending"] = "pending"

    nodes: list[DiagramNode] = Field(description="流程节点")
    headline: str = Field(default="", description="图表标题")
    layout: Literal["horizontal", "vertical"] = "horizontal"

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        direction = "flex-direction: column;" if self.layout == "vertical" else ""
        nodes_html = ""
        for i, node in enumerate(self.nodes):
            d = f' data-gsap-delay="{0.15 * i:.2f}"' if i > 0 else ""
            nodes_html += (
                f'<div class="flow-node {node.state}" data-gsap="node-appear"{d}>'
                f'{node.label}</div>'
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'<div class="flow-steps" style="{direction}" data-gsap="fade-up">'
            f'{nodes_html}'
            "</div></div>"
        )


class StatDevice(BaseModel):
    """关键数字 — 数字从 0 滚动到目标值"""

    device_type: Literal["stat"] = "stat"
    value: str = Field(description="数值，如'92%'")
    label: str = Field(description="数字含义")
    trend: Literal["up", "down", "none"] = "none"

    def render(self, step_title: str = "") -> str:
        trend_class = ""
        trend_icon = ""
        if self.trend == "up":
            trend_class = "good"
            trend_icon = " ↑"
        elif self.trend == "down":
            trend_class = "bad"
            trend_icon = " ↓"
        num_val = self.value.replace("%", "").replace("x", "").strip()
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{step_title or self.label}</div>'
            f'<div class="stat-badge {trend_class}" data-gsap="counter" data-gsap-to="{num_val}">'
            f'<div class="hero-num val">{self.value}{trend_icon}</div>'
            f'<div class="lbl">{self.label}</div>'
            "</div></div>"
        )


class ScreenshotDevice(BaseModel):
    """截图展示 — 静态图片淡入"""

    device_type: Literal["screenshot"] = "screenshot"
    description: str = Field(description="截图内容描述")
    image_path: str = Field(default="")

    def render(self, step_title: str = "") -> str:
        if self.image_path:
            img_html = (
                f'<img src="../{self.image_path}" '
                'style="max-width:100%;max-height:500px;border-radius:8px;'
                'margin-top:20px;border:1px solid var(--border);" '
                f'alt="{self.description}" data-gsap="fade-up">'
            )
        else:
            img_html = (
                '<div class="asset-placeholder" data-gsap="fade-up">'
                f'<div>{self.description}</div>'
                "</div>"
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title">{step_title or "截图"}</div>'
            f'{img_html}'
            "</div>"
        )


# ── 信息/警示类设备 ────────────────────────────────────────────────────────

class WarningDevice(BaseModel):
    """告警提示 — danger(红)/warn(橙)/info(蓝) 三种级别"""

    device_type: Literal["warning"] = "warning"
    level: Literal["danger", "warn", "info"] = "warn"
    title: str = Field(description="告警标题")
    body: str = Field(description="告警详情")
    icon: str = Field(default="")

    def render(self, step_title: str = "") -> str:
        default_icons = {"danger": "⚠️", "warn": "⚡", "info": "💡"}
        icon = self.icon or default_icons.get(self.level, "")
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{self.title}</div>'
            f'<div class="warning {self.level}" data-gsap="stagger-pop">'
            f'<span class="w-icon">{icon}</span>'
            "<div>"
            f'<div class="w-title">{self.title}</div>'
            f'<div class="w-body">{self.body}</div>'
            "</div></div></div>"
        )


class DiffDevice(BaseModel):
    """代码差异 — 红删绿增，文件头标注路径"""

    device_type: Literal["diff"] = "diff"

    class DiffLine(BaseModel):
        type: Literal["add", "del", "ctx"] = "ctx"
        text: str = ""

    headline: str = Field(default="", description="变更说明")
    file_path: str = Field(default="", description="文件路径")
    lines: list[DiffLine] = Field(description="差异行")

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        head_html = ""
        if self.file_path:
            head_html = (
                f'<div class="diff-head">{self.file_path}</div>'
            )
        line_html = ""
        for i, line in enumerate(self.lines):
            d = f' data-gsap-delay="{0.15 * i:.2f}"' if line.type == "add" else ""
            anim = ' data-gsap="stagger-fade"' if line.type == "add" else ""
            safe = line.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            line_html += (
                f'<div class="diff-line {line.type}"{anim}{d}>{safe}</div>'
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'<div class="diff-block" data-gsap="fade-up">{head_html}{line_html}</div>'
            "</div>"
        )


class TimelineDevice(BaseModel):
    """时间线 — 横向步骤推进，done(绿)/current(金+发光)/pending(灰)"""

    device_type: Literal["timeline"] = "timeline"

    class TimelineItem(BaseModel):
        label: str = ""
        sub: str = Field(default="")
        state: Literal["done", "current", "pending"] = "pending"

    headline: str = Field(default="", description="时间线标题")
    items: list[TimelineItem] = Field(description="时间线步骤")

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        steps_html = ""
        for i, item in enumerate(self.items):
            d = f' data-gsap-delay="{0.25 * i:.2f}"' if i > 0 else ""
            state_cls = f" {item.state}" if item.state else ""
            anim = ""
            if item.state == "done":
                anim = ' data-gsap="timeline-dot"'
            elif item.state == "current":
                anim = ' data-gsap="timeline-dot-current"'
            steps_html += (
                f'<div class="t-step">'
                f'<div class="t-dot{state_cls}"{anim}{d}></div>'
                f'<div class="t-label"><strong>{item.label}</strong>{item.sub}</div>'
                "</div>"
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'<div class="timeline-h" data-gsap="fade-up">{steps_html}</div>'
            "</div>"
        )


class TerminalDevice(BaseModel):
    """终端模拟 — 深色背景，绿色提示符，等宽字体"""

    device_type: Literal["terminal"] = "terminal"

    class TerminalLine(BaseModel):
        text: str = ""
        type: Literal["prompt", "output", "comment"] = "output"

    headline: str = Field(default="", description="终端用途")
    lines: list[TerminalLine] = Field(description="终端输出行")

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        type_to_class = {"prompt": "t-prompt", "output": "t-output", "comment": "t-dim"}
        lines_html = ""
        for line in self.lines:
            cls = type_to_class.get(line.type, "t-output")
            safe = line.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if line.type == "prompt":
                lines_html += f'<div><span class="{cls}">$ {safe}</span></div>'
            else:
                lines_html += f'<div><span class="{cls}">{safe}</span></div>'
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'<div class="terminal" data-gsap="fade-up">{lines_html}</div>'
            "</div>"
        )


class KeyComboDevice(BaseModel):
    """快捷键可视化 — 模拟键盘按键样式"""

    device_type: Literal["key_combo"] = "key_combo"

    class KeyCombo(BaseModel):
        keys: list[str] = Field(description="按键列表，如 ['Shift', 'Tab']")
        description: str = Field(default="")

    headline: str = Field(default="", description="快捷键用途")
    combos: list[KeyCombo] = Field(description="组合键列表")

    def render(self, step_title: str = "") -> str:
        title = self.headline or step_title
        combos_html = ""
        for i, combo in enumerate(self.combos):
            d = f' data-gsap-delay="{0.15 * i:.2f}"' if i > 0 else ""
            keys_html = '<span class="plus">+</span>'.join(
                f'<span class="key">{k}</span>' for k in combo.keys
            )
            desc_html = (
                f'<span style="margin-left:8px;font-size:13px;color:var(--text-secondary)">'
                f'{combo.description}</span>'
                if combo.description else ""
            )
            combos_html += (
                f'<div class="key-combo" data-gsap="stagger-fade"{d}>'
                f'{keys_html}{desc_html}</div>'
            )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'{combos_html}'
            "</div>"
        )


class TakeawayDevice(BaseModel):
    """关键结论条 — 左侧 accent 竖线 + 半透明背景"""

    device_type: Literal["takeaway"] = "takeaway"
    text: str = Field(description="结论文本，用 <strong> 标记重点")

    def render(self, step_title: str = "") -> str:
        return (
            '<div class="step-content">'
            f'<div class="takeaway" data-gsap="fade-up">{self.text}</div>'
            "</div>"
        )


# ── ECharts 图表设备 ─────────────────────────────────────────────────────────

class RadarDevice(BaseModel):
    """雷达图 — 多维度能力对比，每项一个独立雷达"""

    device_type: Literal["radar"] = "radar"
    headline: str = Field(default="", description="图表标题")

    class RadarItem(BaseModel):
        name: str = ""
        values: list[float] = Field(description="各维度数值 (0-100)")

    items: list[RadarItem] = Field(description="对比项列表")
    dimensions: list[str] = Field(description="维度名称列表")
    color: str = Field(default="", description="高亮颜色，默认用 accent")

    def render(self, step_title: str = "") -> str:
        import json
        title = self.headline or step_title
        accent = self.color or "#B08D57"
        colors = [accent, "#8B7E6A", "#27ae60", "#ef4444", "#3b82f6", "#f59e0b"]
        series = []
        for i, item in enumerate(self.items):
            series.append({
                "type": "radar",
                "data": [{"value": item.values, "name": item.name}],
                "name": item.name,
                "symbol": "none",
                "lineStyle": {"width": 2, "color": colors[i % len(colors)]},
                "areaStyle": {"opacity": 0.06 if i > 0 else 0.15,
                              "color": colors[i % len(colors)]},
                "itemStyle": {"color": colors[i % len(colors)]},
            })
        option = {
            "radar": {
                "indicator": [{"name": d, "max": 100} for d in self.dimensions],
                "center": ["50%", "55%"],
                "radius": "60%",
                "axisName": {"fontSize": 13, "color": "#8B7E6A"},
            },
            "series": series,
        }
        container = f'<div class="echarts-chart" data-gsap="fade-up" data-echarts=\'{json.dumps(option, ensure_ascii=False)}\'><div class="chart-inner"></div></div>'
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'{container}'
            "</div>"
        )


class BarDevice(BaseModel):
    """柱状图 — 对比数据，支持横向/纵向"""

    device_type: Literal["bar"] = "bar"
    headline: str = Field(default="", description="图表标题")

    class BarSeries(BaseModel):
        name: str = ""
        values: list[float] = Field(description="数值列表")
        color: str = Field(default="")

    categories: list[str] = Field(description="X轴分类")
    series_list: list[BarSeries] = Field(description="数据系列")
    direction: Literal["vertical", "horizontal"] = "vertical"
    subtitle: str = Field(default="")

    def render(self, step_title: str = "") -> str:
        import json
        title = self.headline or step_title
        is_h = self.direction == "horizontal"
        series = []
        for s in self.series_list:
            item = {"type": "bar", "data": s.values, "name": s.name,
                    "barWidth": "40%", "itemStyle": {"borderRadius": [4, 4, 0, 0]}}
            if s.color:
                item["itemStyle"]["color"] = s.color
            series.append(item)
        option = {
            "tooltip": {"trigger": "axis"},
            "grid": {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": True},
            "xAxis": ({"type": "value", "axisLabel": {"fontSize": 12, "color": "#8B7E6A"}}
                      if is_h else
                      {"type": "category", "data": self.categories,
                       "axisLabel": {"fontSize": 13, "color": "#8B7E6A"}}),
            "yAxis": ({"type": "category", "data": self.categories,
                       "axisLabel": {"fontSize": 13, "color": "#8B7E6A"}}
                      if is_h else
                      {"type": "value", "axisLabel": {"fontSize": 12, "color": "#8B7E6A"}}),
            "series": series,
        }
        container = f'<div class="echarts-chart" data-gsap="fade-up" data-echarts=\'{json.dumps(option, ensure_ascii=False)}\'><div class="chart-inner"></div></div>'
        sub_html = (
            f'<div class="step-body" data-gsap="fade-up" data-gsap-delay="0.3">'
            f'{self.subtitle}</div>'
            if self.subtitle else ""
        )
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'{container}{sub_html}'
            "</div>"
        )


class GaugeDevice(BaseModel):
    """仪表盘 — 单个关键指标，半圆仪表盘"""

    device_type: Literal["gauge"] = "gauge"
    headline: str = Field(default="", description="指标标题")
    value: float = Field(description="数值 (0-100)")
    label: str = Field(default="", description="底部标签")
    color: str = Field(default="", description="指针颜色")

    def render(self, step_title: str = "") -> str:
        import json
        title = self.headline or step_title
        c = self.color or "#B08D57"
        option = {
            "series": [{
                "type": "gauge",
                "startAngle": 210, "endAngle": -30,
                "center": ["50%", "60%"],
                "radius": "85%",
                "min": 0, "max": 100,
                "pointer": {"show": True, "length": "70%", "width": 6,
                            "itemStyle": {"color": c}},
                "progress": {"show": True, "roundCap": True, "width": 14,
                             "itemStyle": {"color": c}},
                "axisLine": {"lineStyle": {"width": 14, "color": [[1, "#E5E0D5"]]}},
                "axisTick": {"show": False},
                "splitLine": {"show": False},
                "axisLabel": {"show": False},
                "title": {"show": True, "fontSize": 16, "color": "#8B7E6A",
                          "offsetCenter": [0, "75%"]},
                "detail": {"valueAnimation": True, "fontSize": 56, "fontWeight": 900,
                           "color": c, "offsetCenter": [0, "50%"],
                           "formatter": "{value}"},
            }]
        }
        if self.label:
            option["series"][0]["detail"]["formatter"] = "{value}%\n" + self.label
            option["series"][0]["detail"]["fontSize"] = 48
        container = f'<div class="echarts-chart" data-gsap="fade-up" data-echarts=\'{json.dumps(option, ensure_ascii=False)}\'><div class="chart-inner"></div></div>'
        return (
            '<div class="step-content">'
            f'<div class="step-title" data-gsap="fade-up">{title}</div>'
            f'{container}'
            "</div>"
        )


# ── 设备注册表 ──────────────────────────────────────────────────────────────

DEVICE_REGISTRY: dict[str, type[BaseModel]] = {
    "hook": HookDevice,
    "statement": StatementDevice,
    "compare": CompareDevice,
    "steps": StepsDevice,
    "code": CodeDevice,
    "diagram": DiagramDevice,
    "list": ListDevice,
    "stat": StatDevice,
    "payoff": PayoffDevice,
    "screenshot": ScreenshotDevice,
    "warning": WarningDevice,
    "diff": DiffDevice,
    "timeline": TimelineDevice,
    "terminal": TerminalDevice,
    "key_combo": KeyComboDevice,
    "takeaway": TakeawayDevice,
    "radar": RadarDevice,
    "bar": BarDevice,
    "gauge": GaugeDevice,
}


def render_device(device_type: str, data: dict, step_title: str = "") -> str:
    """将设备声明渲染为 HTML 字符串。"""
    model_cls = DEVICE_REGISTRY.get(device_type)
    if model_cls is None:
        return StatementDevice(headline=step_title).render(step_title)
    try:
        return model_cls(**data).render(step_title)
    except Exception:
        return StatementDevice(headline=step_title).render(step_title)
