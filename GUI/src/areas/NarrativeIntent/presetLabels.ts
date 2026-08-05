/** GUI Refactor Step 7：NarrativeIntent 标签投影层（从 App.tsx 迁移）。
 * 字段名唯一事实源是后端 Schema；这里只做展示翻译——与 prompt_block._LABELS 保持一致。 */

export const SCRIPT_LABELS: Record<string, Record<string, string>> = {
  audience_level: { beginner: '初学者', intermediate: '中级', advanced: '高级' },
  tone: { clear: '清晰平实', warm: '亲切温和', energetic: '活力充沛', calm: '沉稳冷静', playful: '轻松幽默', authoritative: '权威专业' },
  pacing: { slow: '慢节奏', medium: '中速', fast: '快节奏' },
  hook_strategy: { problem_first: '痛点开场', question_first: '悬念提问', contrast_first: '反常识', story_first: '故事开场', none: '无钩子' },
  information_density: { low: '低', medium: '中', high: '高' },
  sentence_style: { short: '短句', medium: '长短句混合', long: '长句' },
  analogy: { true: '使用类比', false: '直述' },
  example_frequency: { low: '少', medium: '中', high: '多' },
  color_system: { light: '浅色', dark: '深色', vivid: '高饱和' },
  typography: { system: '系统字体', serif: '衬线', mono: '等宽' },
  layout: { split: '分屏', fullscreen: '全屏', card: '卡片' },
  motion_language: { static: '静态', subtle: '轻动效', dynamic: '动态' },
  illustration_style: { diagram: '图示', screenshot: '截图', flow: '流程图', abstract: '抽象' },
  subtitle_style: { bottom: '底部', highlighted: '高亮', none: '无' },
  transition_style: { cut: '切', fade: '淡入淡出', slide: '滑动' },
  bgm_direction: { none: '无', ambient: '氛围', energetic: '活力', minimal: '极简' },
}

// 创作方向三组：口播（narrative_direction）/ 视觉（visual_direction）/ 渲染（rendering_defaults）
export const SCRIPT_GROUPS: { group: string; fields: [string, string][] }[] = [
  {
    group: '口播',
    fields: [['audience_level', '受众'], ['tone', '语气'], ['pacing', '节奏'], ['hook_strategy', '钩子'], ['information_density', '密度'], ['sentence_style', '句式'], ['analogy', '类比'], ['example_frequency', '示例']],
  },
  {
    group: '视觉',
    fields: [['color_system', '配色'], ['typography', '字体'], ['layout', '构图'], ['motion_language', '动效'], ['illustration_style', '图示']],
  },
  {
    group: '渲染',
    fields: [['subtitle_style', '字幕'], ['transition_style', '转场'], ['bgm_direction', 'BGM']],
  },
]

export const plabel = (field: string, value: string | boolean) => SCRIPT_LABELS[field]?.[String(value)] ?? String(value)

/** 从 preset 三组参数中查找字段值（narrative → visual → rendering 依次）。 */
export const presetFieldValue = (preset: { narrative_direction?: Record<string, string | boolean>; visual_direction?: Record<string, string>; rendering_defaults?: Record<string, string> } | null | undefined, field: string): string | boolean | null => {
  if (!preset) return null
  const v = (preset.narrative_direction as Record<string, string | boolean> | undefined)?.[field]
    ?? (preset.visual_direction as Record<string, string | boolean> | undefined)?.[field]
    ?? (preset.rendering_defaults as Record<string, string | boolean> | undefined)?.[field]
  return v ?? null
}
