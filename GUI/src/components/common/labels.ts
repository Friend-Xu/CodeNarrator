/** 展示常量（GUI Refactor Step 1 提取）。 */

import type { Tone } from '../../types'

export const toneStyles: Record<Tone, { color: string; background: string; border: string }> = {
  success: { color: '#16845b', background: '#eaf8f1', border: '#cceedd' },
  purple: { color: '#6366f1', background: '#eef0ff', border: '#dfe3ff' },
  warning: { color: '#b56b11', background: '#fff7e8', border: '#f7dfac' },
  info: { color: '#5264c8', background: '#eef0ff', border: '#dfe3ff' },
  neutral: { color: '#6b7280', background: '#f3f5f8', border: '#e3e7ee' },
}

export const statusLabels: Record<string, string> = {
  stale: '已失效', approved: '已批准', draft: '草稿', ready: '就绪',
  open: '待处理', resolved: '已解决', skipped: '已跳过', proposal: '提案',
  generating: '生成中', requested: '待处理', pending: '待处理',
  pass: '通过', warn: '注意', checked: '已检查', fail: '未通过',
}

export const sceneTypeLabels: Record<string, string> = {
  statement: '陈述', comparison: '对比', code: '代码演示', flow: '流程',
  timeline: '时间线', summary: '总结',
}
