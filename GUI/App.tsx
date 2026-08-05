import { useCallback, useEffect, useRef, useState, type ChangeEvent, type ReactNode } from 'react'
import { deriveProgress, type ProductionProgressSummary } from './progress'
import {
  Alert, Avatar, Box, Button, Card, CardContent, Chip, CircularProgress, Dialog, DialogActions,
  DialogContent, DialogTitle, Divider, IconButton, LinearProgress, Menu, MenuItem,
  Drawer, Paper, Stack as MuiStack, TextField, Tooltip, Typography,
} from '@mui/material'
import {
  AddPhotoAlternateRounded, AddRounded, ArrowDropDownRounded, AutoAwesomeRounded,
  CheckCircleRounded, CheckRounded, ChevronRightRounded, CloseRounded,
  DeleteOutlineRounded, DescriptionRounded, EditNoteRounded, ErrorOutlineRounded, FolderOpenRounded,
  GraphicEqRounded, HelpOutlineRounded, ImageRounded, InfoRounded, LayersRounded, MenuBookRounded, NotificationsNoneRounded,
  PlayArrowRounded, PsychologyRounded, SendRounded, SettingsRounded, SmartToyRounded,
  SubtitlesRounded, TaskAltRounded, VideoCameraBackRounded, VisibilityRounded,
  WarningAmberRounded,
} from '@mui/icons-material'

// C-078：Legacy View 过渡标记——存在代码 / 不可导航 / 不可作为默认入口 / 不可产生新数据
const LEGACY_VIEWS: View[] = ['overview', 'review', 'scene']
// C-078 A0：导航定义单一来源——LEGACY_VIEWS 不得加入此 registry
const NAV_ITEMS: [View, string, ReactNode][] = [
  ['script', 'Production Workspace', <AutoAwesomeRounded sx={{ fontSize: 19 }} />],
  ['settings', 'Settings', <SettingsRounded sx={{ fontSize: 19 }} />],
]

type View = 'overview' | 'review' | 'scene' | 'script' | 'settings'
type Tone = 'success' | 'purple' | 'warning' | 'info' | 'neutral'
type Event = { message: string; icon: ReactNode; time: string }

type LayoutValue = string | { xs?: string; sm?: string; md?: string; lg?: string; xl?: string }
type StackProps = Omit<React.ComponentProps<typeof MuiStack>, 'sx'> & {
  justifyContent?: LayoutValue; alignItems?: LayoutValue; flexWrap?: LayoutValue; sx?: object
}
function Stack({ justifyContent, alignItems, flexWrap, sx, ...props }: StackProps) {
  return <MuiStack {...props} sx={{ ...(sx ?? {}), ...(justifyContent ? { justifyContent } : {}), ...(alignItems ? { alignItems } : {}), ...(flexWrap ? { flexWrap } : {}) }} />
}

const toneStyles: Record<Tone, { color: string; background: string; border: string }> = {
  success: { color: '#16845b', background: '#eaf8f1', border: '#cceedd' },
  purple: { color: '#6366f1', background: '#eef0ff', border: '#dfe3ff' },
  warning: { color: '#b56b11', background: '#fff7e8', border: '#f7dfac' },
  info: { color: '#5264c8', background: '#eef0ff', border: '#dfe3ff' },
  neutral: { color: '#6b7280', background: '#f3f5f8', border: '#e3e7ee' },
}
const statusLabels: Record<string, string> = {
  stale: '已失效', approved: '已批准', draft: '草稿', ready: '就绪',
  open: '待处理', resolved: '已解决', skipped: '已跳过', proposal: '提案',
  generating: '生成中', requested: '待处理', pending: '待处理',
  pass: '通过', warn: '注意', checked: '已检查', fail: '未通过',
}
const assetTypeLabels: Record<string, string> = { visual_reference: '视觉参考' }
const eventLabels: Record<string, string> = {
  GenerationStarted: '生成开始', ProposalCreated: '提案已创建',
  MaterialRequested: '素材请求', ValidationCompleted: '校验完成',
  VersionCreated: '版本已创建', SessionResumed: '会话恢复', ErrorOccurred: '错误',
  CompositionStarted: '合成开始', CompositionCompleted: '合成完成',
  CorrectionProposed: '修正提案已创建', CorrectionApplied: '修正已应用',
  QualityCollected: '质量信号已采集',
  ExecutionApproved: '执行已批准', RenderStarted: '渲染开始', RenderCompleted: '渲染完成',
}
const decisionActionLabels: Record<string, string> = {
  accepted: '已接受', rejected: '已拒绝', applied: '已应用', skipped: '已跳过',
}
const sceneTypeLabels: Record<string, string> = {
  statement: '陈述', comparison: '对比', code: '代码演示', flow: '流程',
  timeline: '时间线', summary: '总结',
}

const impactSet = ['Scene 003 · 画面', 'Audio 003 · 配音', 'Subtitle 003 · 字幕']

type StepCardData = { id: string; type: string; duration: string; status: string; tone: Tone; copy: string; icon: ReactNode; keyMessage: string; visualHint: string; factCount: number; sceneType: string }

// ── 后端对接数据层（M1：静态 seed 降级为 fallback，后端可达时用真实投影）──
// 同源适配：生产构建由后端同端口提供（空字符串 = 相对路径，端口变化自动跟随）；
// 开发模式（vite dev 5173）经 GUI/.env.development 的 VITE_BACKEND 指向后端。
const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

type AssetView = { artifact_id: string; version: number; status: string; stale: boolean }
type StepView = { id: string; narration: string; duration_sec: number; intent: string; status: string; key_message: string; visual_hint: string; fact_refs: string[]; scene_type: string }
type ProjEvent = { type: string; payload: Record<string, unknown> }
type MaterialRequestView = {
  request_id: string
  asset_id: string
  target: { artifact_id: string; step_id: string }
  type: string
  description: string
  status: string
  annotation: string
}
type ProposalView = {
  proposal_id: string
  type: string
  target: { artifact_id: string; step_id?: string; field?: string }
  change_summary: string
  impact_set?: string[]
  payload: Record<string, unknown> | null
  status: string
}
type AudioSegmentView = {
  artifact_id: string
  step_id: string
  version: number
  status: string
  expected: number
  actual: number
  path: string
  voice_id: string
}
type SubtitleSegmentView = {
  artifact_id: string
  step_id: string
  version: number
  status: string
  path: string
  format: string
  segment_count: number
  start: number
  end: number
}
type QualityView = {
  snapshot_id: string
  artifact_id: string
  artifact_version: number
  checked_at: string
  warning_count: number
  warnings: string[]
}
type VoiceIdentityView = {
  identity: { voice_id: string; persona: string }
  expressions: Record<string, { emotion: string }>
} | null
type VisualDirectionView = { style: string; desc: string } | null
type Candidate = { voice_id?: string; persona?: string; emotion?: string; style?: string; desc: string }
type DecisionLogEntry = { id: string; proposal: string; origin: string; action: string; ts: number }
type ReviewQueue = {
  required_review: ProposalView[]
  suggested_review: ProposalView[]
  decision_history: DecisionLogEntry[]
}
type Projection = {
  assets: AssetView[]
  steps: StepView[]
  asset_requirements: { asset_id: string; description: string; status: string; referenced_by: string[] }[]
  material_requests: MaterialRequestView[]
  pending_proposals: ProposalView[]
  audio_segments: AudioSegmentView[]
  subtitle_segments: SubtitleSegmentView[]
  voice_identity: VoiceIdentityView
  visual_direction: VisualDirectionView
  review_queue: ReviewQueue
  quality: QualityView | null
  events: ProjEvent[]
  stale_view: string[]
  scene: { type: string; step_id: string; version: number; stale: boolean } | null
  scene_html: string
  knowledge_facts: { id: string; statement: string; source_ref?: string; material_id?: string | null; material_title?: string; excluded: boolean }[]
  knowledge_extracting: boolean
  materials: { id: string; title: string; source: string; source_type: string; collected_at?: string; extraction?: string; extraction_error?: string }[]
  outline: { title: string; total_duration_sec: number; hook: string; contrarian: string; chapters: { title: string; purpose: string; duration_sec: number; fact_refs: string[] }[] } | null
}

const eventIcon: Record<string, ReactNode> = {
  GenerationStarted: <AutoAwesomeRounded />,
  ProposalCreated: <DescriptionRounded />,
  MaterialRequested: <AddPhotoAlternateRounded />,
  ValidationCompleted: <PsychologyRounded />,
  VersionCreated: <CheckCircleRounded />,
  SessionResumed: <TaskAltRounded />,
  ErrorOccurred: <ErrorOutlineRounded />,
  CompositionStarted: <VideoCameraBackRounded />,
  CompositionCompleted: <CheckCircleRounded />,
  QualityCollected: <WarningAmberRounded />,
  ExecutionApproved: <CheckRounded />,
  RenderStarted: <VideoCameraBackRounded />,
  RenderCompleted: <CheckCircleRounded />,
}
const impactLabels: Record<string, string> = {
  scene: '画面', audio: '配音', subtitle: '字幕', timeline: '时间线', preview: '预览',
}

// ── A-007/C-022 修订提案：Proposal 承载 payload/validation（Change Preview 展示）──
type RevisionValidation = Record<string, string>
const validationLabels: Record<string, string> = {
  entity_integrity: '实体保留', numeric_integrity: '数字一致',
  length_check: '长度', style_check: '风格', source_constraint: '源约束',
}
const validationResult: Record<string, string> = {
  pass: '通过', warn: '注意', checked: '已检查', fail: '未通过',
}
const validationTone: Record<string, Tone> = {
  pass: 'success', warn: 'warning', checked: 'neutral', fail: 'warning',
}

function StatusChip({ label, tone }: { label: string; tone: Tone }) {
  const style = toneStyles[tone]
  return <Chip size="small" label={statusLabels[label] ?? label} icon={<Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: style.color }} />} sx={{ bgcolor: style.background, color: style.color, border: `1px solid ${style.border}`, fontWeight: 700, fontSize: 11, '& .MuiChip-icon': { ml: 1, mr: -0.5 } }} />
}
function SectionHeading({ eyebrow, title, detail, action }: { eyebrow: string; title: string; detail?: string; action?: ReactNode }) {
  return <Stack direction="row" justifyContent="space-between" alignItems="flex-end" sx={{ mb: 2.5, gap: 2 }}><Box><Typography sx={{ color: '#6973c9', fontWeight: 800, letterSpacing: 1.3, fontSize: 11, textTransform: 'uppercase' }}>{eyebrow}</Typography><Typography variant="h5" sx={{ mt: .45, fontWeight: 800, letterSpacing: -.6, color: '#242938' }}>{title}</Typography>{detail && <Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>{detail}</Typography>}</Box>{action}</Stack>
}
function PreviewCanvas({ step = '001', compact = false, html = '', note = '', children }: { step?: string; compact?: boolean; html?: string; note?: string; children?: ReactNode }) {
  const wrap = { borderRadius: 3, bgcolor: '#171a2a', p: { xs: 1.5, md: 2.2 }, aspectRatio: compact ? '16/9' : '16/8.6', minHeight: compact ? undefined : 270, position: 'relative', overflow: 'hidden', boxShadow: 'inset 0 0 0 1px rgba(255,255,255,.08)' } as const
  if (html) return <Box aria-label={`Step ${step} 场景预览`} sx={{ ...wrap, '& img': { maxWidth: '100%', display: 'block' }, '& video': { maxWidth: '100%', display: 'block' } }} dangerouslySetInnerHTML={{ __html: html }} />
  return <Box aria-label="场景空预览" sx={wrap}><Stack sx={{ position: 'relative', color: 'white', alignItems: 'center', textAlign: 'center', gap: 1.2, px: 2 }}>{children ?? <><Box sx={{ width: 44, height: 44, borderRadius: 2, bgcolor: 'rgba(95,109,220,.25)', color: '#9da9ff', display: 'grid', placeItems: 'center' }}><VideoCameraBackRounded /></Box><Typography sx={{ fontSize: 14, color: '#d4d9ee', fontWeight: 700 }}>{note || '暂无场景画面'}</Typography><Typography sx={{ fontSize: 11, color: '#8a92b0' }}>每个脚本步骤渲染一个场景；确认场景后这里显示真实画面。</Typography></>}</Stack></Box>
}
// 步意图预览：场景未生成（或不属于选中步）时画布的确定性投影（A-009 字段 + Matrix 场景类型）
function StepIntentPreview({ step, note }: { step?: StepView; note?: string }) {
  if (!step) return <><Box sx={{ width: 44, height: 44, borderRadius: 2, bgcolor: 'rgba(95,109,220,.25)', color: '#9da9ff', display: 'grid', placeItems: 'center' }}><VideoCameraBackRounded /></Box><Typography sx={{ fontSize: 14, color: '#d4d9ee', fontWeight: 700 }}>{note || '暂无选中步骤'}</Typography><Typography sx={{ fontSize: 11, color: '#8a92b0' }}>选中左侧步骤卡片查看该步的画面意图。</Typography></>
  return <Box sx={{ width: '100%' }}><Stack direction="row" spacing={1} justifyContent="center" flexWrap="wrap" useFlexGap><Chip size="small" label={`场景 · ${sceneTypeLabels[step.scene_type] ?? step.scene_type}`} sx={{ bgcolor: 'rgba(95,109,220,.22)', color: '#9da9ff', fontWeight: 700, fontSize: 11 }} /><Chip size="small" label={`${step.duration_sec}s`} sx={{ bgcolor: 'rgba(255,255,255,.12)', color: '#d4d9ee', fontSize: 11 }} />{step.fact_refs.length > 0 && <Chip size="small" label={`依据 ${step.fact_refs.length} 条事实`} sx={{ bgcolor: 'rgba(255,255,255,.12)', color: '#d4d9ee', fontSize: 11 }} />}</Stack><Typography sx={{ mt: 1.4, fontSize: 15, color: '#fff', fontWeight: 800, lineHeight: 1.5 }}>{step.key_message || step.narration}</Typography>{step.visual_hint && <Typography sx={{ mt: .8, fontSize: 12.5, color: '#8a92b0', lineHeight: 1.6 }}>画面提示：{step.visual_hint}</Typography>}{note && <Typography sx={{ mt: 1.2, fontSize: 11, color: '#8a92b0' }}>{note}</Typography>}</Box>
}
const requestTone: Record<string, Tone> = { open: 'warning', resolved: 'success', skipped: 'neutral' }
function MaterialRequestCard({ request, onUpload, onReference, onSkip }: { request: MaterialRequestView; onUpload: () => void; onReference: () => void; onSkip: () => void }) {
  const open = request.status === 'open'
  return <Card variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e7e9f1', boxShadow: '0 12px 34px rgba(50,58,110,.05)' }}><CardContent sx={{ p: { xs: 2.2, md: 3 }, '&:last-child': { pb: { xs: 2.2, md: 3 } } }}><Stack direction={{ xs: 'column', sm: 'row' }} spacing={2.2} alignItems={{ sm: 'center' }}><Box sx={{ width: 48, height: 48, borderRadius: 2.5, display: 'grid', placeItems: 'center', bgcolor: '#fff6e5', color: '#c67d1b', flexShrink: 0 }}><AddPhotoAlternateRounded /></Box><Box sx={{ flex: 1 }}><Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap"><Typography sx={{ fontWeight: 800 }}>需要素材：{request.description}</Typography><StatusChip label={request.status} tone={requestTone[request.status] ?? 'neutral'} /></Stack><Typography variant="body2" color="text.secondary" sx={{ mt: .7 }}>目标：Scene {request.target?.step_id ?? '?'} · {assetTypeLabels[request.type] ?? request.type}</Typography>{request.annotation && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>已补充：{request.annotation}</Typography>}</Box><Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap><Button size="small" variant="contained" startIcon={<AddPhotoAlternateRounded />} onClick={onUpload} disabled={!open} sx={{ bgcolor: '#626ed1' }}>上传</Button><Button size="small" variant="outlined" startIcon={<AutoAwesomeRounded />} onClick={onReference} disabled={!open} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>提供示意</Button><Button size="small" color="inherit" onClick={onSkip} disabled={!open} sx={{ color: '#9299a8' }}>跳过</Button></Stack></Stack></CardContent></Card>
}
// ── 大纲版式预制卡（2026-08-04 裁决：选版式 → 生成 1 版；无默认必须选）──
type OutlineView = { title: string; total_duration_sec: number; hook: string; contrarian: string; chapters: { title: string; purpose: string; duration_sec: number; fact_refs: string[] }[] }
const OUTLINE_STYLES = [
  { key: '由浅入深', icon: <MenuBookRounded />, desc: '按概念复杂度递进，先基础后进阶', fit: '适合系统教学 · 入门教程', skeleton: '基础概念 → 核心用法 → 收束' },
  { key: '按场景', icon: <LayersRounded />, desc: '按真实使用场景组织章节，贴近任务', fit: '适合实操指南 · 怎么用', skeleton: '场景一 → 场景二 → 收束' },
  { key: '按痛点', icon: <ErrorOutlineRounded />, desc: '按常见问题组织，先解决最痛的', fit: '适合避坑 · 排查', skeleton: '常见坑 → 避坑指南 → 收束' },
]
function OutlineContent({ outline }: { outline: OutlineView }) {
  return <Stack spacing={1.4}>
    {outline.hook && <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#dfe3ff', bgcolor: '#f7f8ff' }}><Typography variant="caption" sx={{ color: '#6973d3', fontWeight: 800 }}>开场钩子</Typography><Typography variant="body2" sx={{ mt: .4, color: '#4d5468', lineHeight: 1.55 }}>{outline.hook}</Typography></Paper>}
    {outline.contrarian && <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#eadff5', bgcolor: '#fbf7fe' }}><Typography variant="caption" sx={{ color: '#7a4a9e', fontWeight: 800 }}>反直觉点</Typography><Typography variant="body2" sx={{ mt: .4, color: '#4d5468', lineHeight: 1.55 }}>{outline.contrarian}</Typography></Paper>}
    <Paper variant="outlined" sx={{ borderRadius: 2.5, borderColor: '#e9ebf2', overflow: 'hidden' }}>{outline.chapters.map((ch, i) => <Stack key={`${ch.title}-${i}`} direction="row" spacing={1.4} alignItems="flex-start" sx={{ px: 1.8, py: 1.3, borderTop: i ? '1px solid #eef0f5' : 'none' }}><Box sx={{ width: 24, height: 24, borderRadius: 1.2, bgcolor: '#eef0ff', color: '#6973d3', display: 'grid', placeItems: 'center', fontSize: 11.5, fontWeight: 800, flexShrink: 0 }}>{i + 1}</Box><Box sx={{ flex: 1, minWidth: 0 }}><Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap"><Typography sx={{ fontSize: 13, fontWeight: 800 }}>{ch.title}</Typography>{ch.duration_sec > 0 && <Chip size="small" label={`${ch.duration_sec}s`} sx={{ height: 18, fontSize: 10.5, bgcolor: '#f3f5f8', color: '#6b7280' }} />}{ch.fact_refs.length > 0 && <Chip size="small" label={`依据 ${ch.fact_refs.length} 条事实`} sx={{ height: 18, fontSize: 10.5, bgcolor: '#eef0ff', color: '#6973d3' }} />}</Stack>{ch.purpose && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>{ch.purpose}</Typography>}</Box></Stack>)}</Paper>
  </Stack>
}
function StepCard({ step, selected, onSelect, onRevision, onApprove, pending }: { step: StepCardData; selected: boolean; onSelect: () => void; onRevision: () => void; onApprove: () => void; pending?: boolean }) {
  return <Card variant="outlined" component="article" onClick={onSelect} sx={{ cursor: 'pointer', borderRadius: 3, borderColor: selected ? '#8c96ed' : '#e5e8f0', bgcolor: selected ? '#fafaff' : 'rgba(255,255,255,.78)', boxShadow: selected ? '0 8px 24px rgba(85,97,195,.10)' : 'none' }}><CardContent sx={{ p: 2.2, '&:last-child': { pb: 2.2 } }}><Stack direction="row" justifyContent="space-between" alignItems="flex-start"><Stack direction="row" spacing={1.2} alignItems="center"><Box sx={{ width: 32, height: 32, borderRadius: 1.8, bgcolor: toneStyles[step.tone].background, color: toneStyles[step.tone].color, display: 'grid', placeItems: 'center' }}>{step.icon}</Box><Box><Typography sx={{ fontWeight: 800, fontSize: 14 }}>Step {step.id}</Typography><Typography variant="caption" color="text.secondary">{step.type} · {step.duration} · {sceneTypeLabels[step.sceneType] ?? step.sceneType} 场景</Typography></Box></Stack><Stack direction="row" spacing={1} alignItems="center">{pending && <StatusChip label="待确认修订" tone="warning" />}{step.factCount > 0 && <Chip size="small" label={`依据 ${step.factCount} 条事实`} sx={{ height: 18, fontSize: 10.5, bgcolor: '#eef0ff', color: '#6973d3' }} />}<StatusChip label={step.status} tone={step.tone} /></Stack></Stack><Typography variant="caption" sx={{ display: 'block', mt: 1.6, color: '#6973d3', fontWeight: 800, fontSize: 11, letterSpacing: .5 }}>视觉意图</Typography><Typography variant="body2" sx={{ lineHeight: 1.6, color: '#4d5468', fontSize: 13 }}>{step.keyMessage || '—'}</Typography>{step.visualHint && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .6 }}>画面：{step.visualHint}</Typography>}<Typography variant="body2" sx={{ mt: 1.6, lineHeight: 1.7, color: '#51596c' }}>“{step.copy}”</Typography><Stack direction="row" spacing={1} sx={{ mt: 2 }}><Button size="small" startIcon={<EditNoteRounded />} onClick={(event) => { event.stopPropagation(); onRevision() }} sx={{ color: '#626ed1', px: 0 }}>请求修订</Button><Button size="small" startIcon={<CheckRounded />} onClick={(event) => { event.stopPropagation(); onApprove() }} sx={{ color: '#16845b', px: 0 }}>批准</Button></Stack></CardContent></Card>
}
function ChangePreviewPanel({ stepId, onCancel, onConfirm, onRegenerate, impact = impactSet, payload, validation, warning }: { stepId: string; onCancel: () => void; onConfirm: () => void; onRegenerate: () => void; impact?: string[]; payload?: { old_value: string; new_value: string } | null; validation?: RevisionValidation; warning?: string }) {
  return <Paper variant="outlined" sx={{ mt: 2, p: 2, borderRadius: 2.5, bgcolor: '#fafaff', borderColor: '#dfe3ff' }}><Typography sx={{ fontWeight: 800, fontSize: 14 }}>变更预览 · Step {stepId}</Typography><Typography variant="caption" color="text.secondary">只读影响范围投影，确认后才提交修订提案并应用（禁止直接替换当前版本）。</Typography>{payload && <Box sx={{ mt: 1.6, p: 1.4, borderRadius: 2, bgcolor: '#fff', border: '1px solid #e4e7f1' }}><Typography variant="caption" color="text.secondary">旁白候选（旧 → 新）</Typography><Typography variant="body2" sx={{ mt: .6, color: '#8b93a5', textDecoration: 'line-through' }}>{payload.old_value}</Typography><Typography variant="body2" sx={{ mt: .8, color: '#242938', fontWeight: 700 }}>{payload.new_value}</Typography></Box>}{warning && <Alert severity="info" sx={{ mt: 1.2, borderRadius: 2 }}>{warning}</Alert>}{validation && <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.2 }}>{Object.entries(validation).map(([key, value]) => <StatusChip key={key} label={`${validationLabels[key] ?? key} ${validationResult[value] ?? value}`} tone={validationTone[value] ?? 'neutral'} />)}</Stack>}<Typography sx={{ fontWeight: 800, fontSize: 13, mt: 2 }}>影响范围</Typography><Stack spacing={.7} sx={{ mt: .7 }}>{impact.map((item) => <Stack direction="row" spacing={1} alignItems="center" key={item}><CheckCircleRounded sx={{ fontSize: 16, color: '#6973d3' }} /><Typography variant="body2">{item}</Typography></Stack>)}</Stack><Stack direction="row" justifyContent="flex-end" spacing={1} sx={{ mt: 1.5 }}><Button size="small" onClick={onRegenerate}>重新生成候选</Button><Button size="small" onClick={onCancel}>取消</Button><Button size="small" variant="contained" onClick={onConfirm} sx={{ bgcolor: '#626ed1' }}>确认提交修订</Button></Stack></Paper>
}
function ActivityStream({ activities }: { activities: Event[] }) {
  return <Box component="aside" aria-label="活动流" sx={{ width: { xs: 240, md: 282 }, flexShrink: 0, overflowY: 'auto', bgcolor: 'rgba(255,255,255,.62)', borderLeft: { md: '1px solid #e8eaf1' }, p: { xs: 2, md: 2.3 } }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 30, height: 30, borderRadius: 1.8, bgcolor: '#eef0ff', color: '#626ed1', display: 'grid', placeItems: 'center' }}><GraphicEqRounded sx={{ fontSize: 17 }} /></Box><Box><Typography sx={{ fontSize: 14, fontWeight: 800 }}>活动流</Typography><Typography variant="caption" color="text.secondary">系统观察平面</Typography></Box></Stack><Box sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: '#4bc48b', boxShadow: '0 0 0 4px #e8f8f0' }} /></Stack><Divider sx={{ my: 2.4 }} /><Typography sx={{ fontSize: 11, color: '#969eae', fontWeight: 800, letterSpacing: 1, mb: 1.5 }}>执行事件</Typography><Stack spacing={2.1}>{activities.map((event, index) => <Stack direction="row" spacing={1.2} key={`${event.time}-${index}`}><Box sx={{ width: 27, height: 27, borderRadius: 1.5, bgcolor: index === 0 ? '#eef0ff' : '#f4f5f8', color: index === 0 ? '#626ed1' : '#7d8799', display: 'grid', placeItems: 'center', flexShrink: 0, '& svg': { fontSize: 16 } }}>{event.icon}</Box><Box><Typography sx={{ fontSize: 12.5, lineHeight: 1.45, fontWeight: index === 0 ? 700 : 500 }}>{event.message}</Typography><Typography variant="caption" color="text.secondary">{event.time}</Typography></Box></Stack>)}</Stack><Box sx={{ mt: 4, p: 1.5, borderRadius: 2.5, bgcolor: '#f7f8fc' }}><Stack direction="row" spacing={1} alignItems="flex-start"><SmartToyRounded sx={{ color: '#777fdb', fontSize: 18, mt: .2 }} /><Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.5 }}>只记录系统事件，不承载对话或 Agent 思考。</Typography></Stack></Box></Box>
}

// C-078：Beta Surface · Settings 最小壳（仅 Application / Version / Project Info——产品信息，非生产控制面）
function SettingsPanel() {
  const [proj, setProj] = useState<ScriptProj | null>(null)
  useEffect(() => {
    fetch(`${BACKEND}/api/script/workspace`).then(r => r.ok ? r.json() : null).then(setProj).catch(() => setProj(null))
  }, [])
  return <Box>
    <SectionHeading eyebrow="Beta Surface · 04" title="Settings" detail="Beta 期最小化设置——产品信息，不是生产控制面。" />
    <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', maxWidth: 720 }}>
      <Stack spacing={2}>
        <Box>
          <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Application</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: .4, lineHeight: 1.6 }}>
            CodeNarrator —— Agent 驱动的技术内容生产 IDE：给一个技术文章 / GitHub 项目，生成专业解释视频。
          </Typography>
        </Box>
        <Divider />
        <Box>
          <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Version</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>Beta</Typography>
        </Box>
        <Divider />
        <Box>
          <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Project Info</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: .4, lineHeight: 1.6 }}>
            工作区：{proj?.workspace_dir ?? '未创建工作区'}
            {proj?.generation_context?.input_source ? ` · 输入源：${proj.generation_context.input_source}` : ''}
          </Typography>
        </Box>
      </Stack>
    </Paper>
  </Box>
}

function Overview({ emit, proj, busy, onNavigate, onPickUpload, onReference, onSkipMaterial, onAcceptOutline, onRejectOutline, onProposeOutline, onAddMaterial, onReviewFact, onRemoveMaterial, onRetryExtraction, onGenerateScript, onGenerateScene, onProposeFinalize }: { emit: (message: string, icon?: ReactNode) => void; proj: Projection | null; busy: string | null; onNavigate: (view: View) => void; onPickUpload: (requestId: string) => void; onReference: (requestId: string) => void; onSkipMaterial: (requestId: string) => void; onAcceptOutline: (proposalId: string) => void; onRejectOutline: (proposalId: string) => void; onProposeOutline: (strategy: string) => void; onAddMaterial: () => void; onReviewFact: (factId: string, excluded: boolean) => void; onRemoveMaterial: (materialId: string) => void; onRetryExtraction: (materialId: string) => void; onGenerateScript: () => void; onGenerateScene: () => void; onProposeFinalize: () => void }) {
  const [active, setActive] = useState<string>('material')
  const [showHistory, setShowHistory] = useState(false)
  const requests = proj?.material_requests ?? []
  const creationProposals = (proj?.pending_proposals ?? []).filter((p) => p.type === 'creation' && p.target?.artifact_id === 'outline')
  const asset = (aid: string) => proj?.assets.find(a => a.artifact_id === aid)
  const fresh = (aid: string) => { const a = asset(aid); return !!a && !a.stale }
  // 旅程节点状态：done（已完成）/ redo（需重做）/ missing（缺失或失效）——当前 = 第一个非 done
  const audioAssets = proj?.assets.filter((a) => a.artifact_id.startsWith('audio_')) ?? []
  const raw: Record<string, 'done' | 'redo' | 'missing'> = {
    material: fresh('material') ? 'done' : 'missing',
    knowledge: fresh('knowledge') ? 'done' : 'missing',
    outline: asset('outline') ? (asset('outline')?.stale ? 'redo' : 'done') : 'missing',
    script: asset('script') ? (asset('script')?.stale ? 'redo' : 'done') : 'missing',
    scene: asset('scene') ? (asset('scene')?.stale ? 'redo' : 'done') : 'missing',
    audio: audioAssets.length === 0 ? 'missing' : audioAssets.every((a) => a.stale) ? 'redo' : 'done',
    final: asset('final') ? (asset('final')?.stale ? 'redo' : 'done') : 'missing',
  }
  const order = ['material', 'knowledge', 'outline', 'script', 'scene', 'audio', 'final'] as const
  const currentKey = order.find((k) => raw[k] !== 'done') ?? 'final'
  useEffect(() => { setActive(currentKey) }, [currentKey])
  const stateOf = (key: string): 'done' | 'redo' | 'current' | 'todo' =>
    raw[key] === 'done' ? 'done' : raw[key] === 'redo' ? 'redo' : key === currentKey ? 'current' : 'todo'
  const defs: { key: string; label: string; num: string; icon: ReactNode }[] = [
    { key: 'material', label: '素材', num: '①', icon: <ImageRounded /> },
    { key: 'knowledge', label: '知识', num: '②', icon: <PsychologyRounded /> },
    { key: 'outline', label: '大纲', num: '③', icon: <DescriptionRounded /> },
    { key: 'script', label: '脚本', num: '④', icon: <EditNoteRounded /> },
    { key: 'scene', label: '画面', num: '⑤', icon: <VideoCameraBackRounded /> },
    { key: 'audio', label: '配音', num: '⑥', icon: <GraphicEqRounded /> },
    { key: 'final', label: '出片', num: '⑦', icon: <CheckCircleRounded /> },
  ]
  const stageTone: Record<string, { color: string; bg: string; ring: string; mark: ReactNode | null }> = {
    done: { color: '#16845b', bg: '#eaf8f1', ring: '#cceedd', mark: <CheckRounded sx={{ fontSize: 13 }} /> },
    redo: { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', mark: <WarningAmberRounded sx={{ fontSize: 13 }} /> },
    current: { color: '#4e5ac3', bg: '#eef0ff', ring: '#8c96ed', mark: null },
    todo: { color: '#9aa1b1', bg: '#f3f5f8', ring: '#e3e7ee', mark: null },
  }
  const activeDef = defs.find((d) => d.key === active) ?? defs[0]
  const activeState = stateOf(active)
  const activeTone = stageTone[activeState]
  const currentIndex = defs.findIndex((d) => d.key === currentKey)
  const primaryAction = (key: string): { label: string; onClick: () => void; busyKey: string } | null => {
    if (key === 'material') return { label: '添加素材', onClick: onAddMaterial, busyKey: '' }
    if (key === 'outline') return null  // 版式卡承载生成（2026-08-04 裁决：选版式才生成）
    if (key === 'script') return { label: busy === 'script' ? '生成中（LLM 约 10~30 秒）…' : '生成脚本', onClick: onGenerateScript, busyKey: 'script' }
    if (key === 'scene') return { label: '去生成场景', onClick: onGenerateScene, busyKey: '' }
    if (key === 'audio') return { label: '去生成配音', onClick: onGenerateScene, busyKey: '' }
    if (key === 'final') return { label: busy === 'finalize' ? '导出中…' : '开始导出', onClick: onProposeFinalize, busyKey: 'finalize' }
    return null
  }
  const action = primaryAction(active)
  const activeCaption: Record<string, string> = {
    material: '把文档/仓库 URL 交给工具，收进素材池（可多份累加，不覆盖）。',
    knowledge: '素材收集时 LLM 提取的事实要点——可移除不相关事实，移除后大纲需重做。',
    outline: '选择版式后生成 1 版章节结构，由你确认；不满意可换版式。',
    script: '按大纲逐步生成口播旁白，可在「步骤审阅」逐段修订。',
    scene: '每个脚本步骤渲染一个画面（场景）——AI 产候选，你确认。',
    audio: '为每个步骤生成语音（Edge TTS 免费），可试听、重生成。',
    final: '锁定素材、脚本、场景与媒体版本，导出最终讲解页（高风险，需二次确认）。',
  }
  const renderDetail = (key: string): ReactNode => {
    if (key === 'material') return <Stack spacing={1}>{(proj?.materials ?? []).length === 0 ? <Typography variant="body2" color="text.secondary">尚未收集素材——添加后自动提取知识（LLM 约 10~30 秒）。</Typography> : (proj?.materials ?? []).map((m) => <Paper key={m.id || m.source + m.title} variant="outlined" sx={{ px: 1.6, py: 1.2, borderRadius: 2.5, borderColor: '#e9ebf2', bgcolor: '#fff' }}><Stack direction="row" spacing={1.2} alignItems="center"><Box sx={{ width: 26, height: 26, borderRadius: 1.5, bgcolor: '#eef0ff', color: '#6973d3', display: 'grid', placeItems: 'center', flexShrink: 0 }}><ImageRounded sx={{ fontSize: 14 }} /></Box><Box sx={{ minWidth: 0, flex: 1 }}><Typography sx={{ fontSize: 13.5, fontWeight: 700 }}>{m.title}</Typography><Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>来源：{m.source}{m.source_type ? ` · ${m.source_type}` : ''}</Typography>{m.extraction === 'failed' ? <Stack direction="row" spacing={.6} alignItems="center" sx={{ mt: .5 }}><ErrorOutlineRounded sx={{ fontSize: 13, color: '#c05a63' }} /><Tooltip title={m.extraction_error || 'LLM 提取失败'}><Typography variant="caption" sx={{ fontSize: 11, color: '#c05a63', fontWeight: 700, cursor: 'help' }}>提取失败</Typography></Tooltip><Button size="small" onClick={() => onRetryExtraction(m.id)} sx={{ minWidth: 0, px: .6, fontSize: 11, color: '#626ed1', fontWeight: 700 }}>重试</Button></Stack> : m.extraction === 'pending' ? <Stack direction="row" spacing={.6} alignItems="center" sx={{ mt: .5 }}><CircularProgress size={10} sx={{ color: '#626ed1' }} /><Typography variant="caption" sx={{ fontSize: 11, color: '#626ed1', fontWeight: 700 }}>正在提取知识…</Typography></Stack> : <Stack direction="row" spacing={.6} alignItems="center" sx={{ mt: .5 }}><CheckCircleRounded sx={{ fontSize: 13, color: '#16845b' }} /><Typography variant="caption" sx={{ fontSize: 11, color: '#16845b', fontWeight: 700 }}>已提取</Typography></Stack>}</Box>{m.id && <Tooltip title="删除素材（分情况确认）"><IconButton size="small" onClick={() => onRemoveMaterial(m.id)} sx={{ color: '#b9becb', '&:hover': { color: '#c05a63', bgcolor: '#fdf0f0' }, flexShrink: 0 }}><DeleteOutlineRounded sx={{ fontSize: 17 }} /></IconButton></Tooltip>}</Stack></Paper>)}</Stack>
    if (key === 'knowledge') return <Stack spacing={.8}>{proj?.knowledge_extracting ? <Paper variant="outlined" sx={{ px: 1.6, py: 1.2, borderRadius: 2.5, borderColor: '#e2e5f5', bgcolor: '#f7f8ff' }}><Stack direction="row" spacing={1.2} alignItems="center"><CircularProgress size={16} sx={{ color: '#626ed1' }} /><Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468' }}>正在提取知识（LLM 约 10~30 秒）…新事实提取完成后自动出现。</Typography></Stack></Paper> : null}{(proj?.knowledge_facts ?? []).map((f) => <Paper key={f.id} variant="outlined" sx={{ px: 1.6, py: 1.2, borderRadius: 2.5, borderColor: f.excluded ? '#eee9e3' : '#e9ebf2', bgcolor: f.excluded ? '#faf8f5' : '#fff' }}><Stack direction="row" spacing={1} alignItems="flex-start"><Typography variant="body2" sx={{ fontSize: 12.5, color: f.excluded ? '#9aa1b1' : '#4d5468', flex: 1, textDecoration: f.excluded ? 'line-through' : 'none', lineHeight: 1.5 }}>{f.statement}</Typography><Button size="small" onClick={() => onReviewFact(f.id, !f.excluded)} sx={{ flexShrink: 0, px: .8, minWidth: 0, fontSize: 11.5, color: f.excluded ? '#9299a8' : '#c05a63', fontWeight: 700 }}>{f.excluded ? '恢复' : '移除'}</Button></Stack><Typography variant="caption" sx={{ display: 'block', mt: .4, color: '#8a91a0', fontSize: 11, lineHeight: 1.5 }}>出处：{f.source_ref || '—'}{f.material_title ? ` · 来自素材《${f.material_title}》` : ''}</Typography></Paper>)}{(proj?.knowledge_facts ?? []).length === 0 && !proj?.knowledge_extracting && <Typography variant="body2" color="text.secondary">收集素材后自动提取事实要点。</Typography>}</Stack>
    if (key === 'outline') return creationProposals.length
      ? (() => {
          const p = creationProposals[0]
          const payload = p.payload as { version_label?: string; strategy?: string; fallback?: boolean; hook?: string; contrarian?: string; outline?: OutlineView } | null
          const oc = payload?.outline
          return <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3, borderColor: '#e7e9f1', boxShadow: '0 12px 34px rgba(50,58,110,.05)' }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1.2}>
              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                <Typography sx={{ fontWeight: 800 }}>大纲提案 · {payload?.version_label ?? p.proposal_id}</Typography>
                <StatusChip label={p.status} tone="info" />
                {payload?.strategy && <Chip size="small" label={`版式：${payload.strategy}`} sx={{ bgcolor: '#eef0ff', color: '#6973d3', fontWeight: 700, fontSize: 10.5 }} />}
                {payload?.fallback && <Chip size="small" label="降级模板" sx={{ bgcolor: '#fff3e6', color: '#b56b11', fontWeight: 700, fontSize: 10.5 }} />}
              </Stack>
              <Stack direction="row" spacing={1} flexShrink={0}>
                <Button size="small" variant="outlined" startIcon={<CloseRounded />} onClick={() => onRejectOutline(p.proposal_id)} sx={{ borderColor: '#e1e3eb', color: '#737b8e' }}>换版式</Button>
                <Button size="small" variant="contained" startIcon={<CheckRounded />} onClick={() => onAcceptOutline(p.proposal_id)} sx={{ bgcolor: '#626ed1' }}>采用</Button>
              </Stack>
            </Stack>
            {oc && <Box sx={{ mt: 2 }}><OutlineContent outline={{ title: oc.title ?? '', hook: payload?.hook ?? '', contrarian: payload?.contrarian ?? '', chapters: oc.chapters ?? [] }} /></Box>}
          </Paper>
        })()
      : proj?.outline && !asset('outline')?.stale
        ? <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3, borderColor: '#e7e9f1', boxShadow: '0 12px 34px rgba(50,58,110,.05)' }}>
            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap"><Typography sx={{ fontWeight: 800 }}>大纲定稿 · {proj.outline.title}</Typography><Chip size="small" label="已定稿" sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10.5 }} /><Typography variant="caption" color="text.secondary">共 {proj.outline.chapters.length} 章 · {(proj.outline.total_duration_sec / 60).toFixed(1)} 分钟</Typography></Stack>
            <Box sx={{ mt: 2 }}><OutlineContent outline={proj.outline} /></Box>
          </Paper>
        : <Stack spacing={1.4}>
            {asset('outline')?.stale && <Alert severity="warning" sx={{ borderRadius: 2.5 }}>大纲需重做——知识事实变化导致失效，重新选择版式生成。</Alert>}
            {OUTLINE_STYLES.map((s) => <Paper key={s.key} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fff', '&:hover': { borderColor: '#8c96ed', bgcolor: '#fafaff' } }}><Stack direction="row" spacing={1.4} alignItems="center"><Box sx={{ width: 38, height: 38, borderRadius: 2, bgcolor: '#eef0ff', color: '#6973d3', display: 'grid', placeItems: 'center', flexShrink: 0 }}>{s.icon}</Box><Box sx={{ flex: 1, minWidth: 0 }}><Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap"><Typography sx={{ fontSize: 13.5, fontWeight: 800 }}>{s.key}</Typography><Typography variant="caption" color="text.secondary">{s.fit}</Typography></Stack><Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', mt: .3 }}>{s.desc}</Typography><Typography variant="caption" sx={{ display: 'block', mt: .4, color: '#8a91a0' }}>章节骨架：{s.skeleton}</Typography></Box><Button size="small" variant="contained" startIcon={busy === 'outline' ? <CircularProgress size={13} color="inherit" /> : <AutoAwesomeRounded />} onClick={() => onProposeOutline(s.key)} disabled={busy !== null} sx={{ bgcolor: '#626ed1', flexShrink: 0 }}>{busy === 'outline' ? '生成中…' : '按此版式生成'}</Button></Stack></Paper>)}
          </Stack>
    if (key === 'script') return (proj?.steps ?? []).length
      ? <Stack spacing={1}>{proj!.steps.slice(0, 8).map((s) => <Paper key={s.id} variant="outlined" sx={{ px: 1.6, py: 1.2, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fff' }}><Stack direction="row" spacing={1.2} alignItems="center"><Typography sx={{ fontSize: 12, fontWeight: 800, color: '#626ed1', flexShrink: 0 }}>{s.id}</Typography><Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.narration}</Typography></Stack></Paper>)}<Button size="small" sx={{ alignSelf: 'flex-start', color: '#626ed1' }} onClick={() => onNavigate('review')}>去步骤审阅 →</Button></Stack>
      : <Typography variant="body2" color="text.secondary">脚本按大纲逐步生成口播旁白，可在「步骤审阅」逐段修订。</Typography>
    if (key === 'scene') return <>{proj?.scene_html ? <Box sx={{ borderRadius: 2.5, overflow: 'hidden', bgcolor: '#171a2a', '& img': { maxWidth: '100%', display: 'block' } }} dangerouslySetInnerHTML={{ __html: proj.scene_html }} /> : <Typography variant="body2" color="text.secondary">每个脚本步骤渲染一个画面（场景）——场景由 AI 生成候选、你确认。</Typography>}{requests.length > 0 && <Stack spacing={1.2} sx={{ mt: 1.6 }}>{requests.map((request) => <MaterialRequestCard key={request.request_id} request={request} onUpload={() => onPickUpload(request.request_id)} onReference={() => onReference(request.request_id)} onSkip={() => onSkipMaterial(request.request_id)} />)}</Stack>}<Button size="small" sx={{ mt: 1.4, color: '#626ed1' }} onClick={() => onNavigate('scene')}>去场景预览 →</Button></>
    if (key === 'audio') return <>{proj?.audio_segments?.length ? <Stack spacing={1}>{(proj?.audio_segments ?? []).map((a) => <Paper key={a.artifact_id} variant="outlined" sx={{ px: 1.6, py: 1.2, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fff' }}><Stack direction="row" spacing={1.2} alignItems="center"><Typography sx={{ fontSize: 12, fontWeight: 800, color: '#626ed1', flexShrink: 0 }}>{a.step_id}</Typography><Typography variant="caption" color="text.secondary" sx={{ flexShrink: 0 }}>{a.actual}s</Typography><audio controls preload="none" src={`${BACKEND}/api/media/${a.path}`} style={{ height: 28, marginLeft: 'auto' }} /></Stack></Paper>)}</Stack> : <Typography variant="body2" color="text.secondary">为每个步骤生成语音（Edge TTS 免费），可试听、重生成。</Typography>}<Button size="small" sx={{ mt: 1.4, color: '#626ed1' }} onClick={() => onNavigate('scene')}>去场景预览（配音 / 字幕）→</Button></>
    if (key === 'final') return raw.final === 'done'
      ? <Stack direction="row" spacing={1.5} alignItems="center" flexWrap="wrap"><CheckCircleRounded sx={{ color: '#16845b' }} /><Typography variant="body2" color="text.secondary">成品已导出——资产版本已锁定，可随时查看。</Typography><Button size="small" variant="contained" startIcon={<PlayArrowRounded />} onClick={() => window.open('/api/export', '_blank')} sx={{ bgcolor: '#626ed1' }}>查看成品</Button></Stack>
      : <Typography variant="body2" color="text.secondary">锁定素材、脚本、场景与媒体版本，导出最终讲解页（高风险操作，需二次确认）。</Typography>
    return null
  }
  return <Box><SectionHeading eyebrow="创作旅程 · 01" title="从文档到出片" detail={proj ? `共 7 步 · 当前第 ${currentIndex + 1} 步（${defs[currentIndex].label}）` : '加载项目状态…'} action={<Stack direction="row" spacing={1}><Button variant="outlined" startIcon={<AddPhotoAlternateRounded />} onClick={onAddMaterial} disabled={busy !== null} sx={{ borderColor: '#e0e3ec', color: '#5c6477' }}>添加素材</Button><Button variant="outlined" onClick={() => emit('项目设置已打开', <TaskAltRounded />)} sx={{ borderColor: '#e0e3ec', color: '#5c6477' }}>项目设置</Button></Stack>} /><Stack direction="row" spacing={1.2} sx={{ overflowX: 'auto', pb: 1.5, pt: .5 }}>{defs.map((d) => { const st = stateOf(d.key); const t = stageTone[st]; const isActive = active === d.key; return <Button key={d.key} onClick={() => setActive(d.key)} sx={{ flexShrink: 0, display: 'flex', flexDirection: 'column', gap: .7, px: 1.7, py: 1.4, borderRadius: 3, border: `1.5px solid ${isActive ? t.ring : '#e6e9f1'}`, bgcolor: isActive ? t.bg : 'rgba(255,255,255,.8)', minWidth: 0, textTransform: 'none', color: '#333a4e', boxShadow: st === 'current' ? '0 6px 18px rgba(85,97,195,.12)' : 'none', '&:hover': { borderColor: t.ring } }}><Stack direction="row" spacing={.7} alignItems="center"><Box sx={{ width: 26, height: 26, borderRadius: '50%', display: 'grid', placeItems: 'center', bgcolor: t.bg, color: t.color, border: `1px solid ${t.ring}`, '& svg': { fontSize: 15 } }}>{d.icon}</Box><Typography sx={{ fontSize: 13, fontWeight: 800 }}>{d.num} {d.label}</Typography></Stack><Stack direction="row" spacing={.6} alignItems="center">{t.mark}<Typography sx={{ fontSize: 11, color: t.color, fontWeight: 700 }}>{st === 'done' ? '已完成' : st === 'redo' ? '需重做' : st === 'current' ? '当前步骤' : '未开始'}</Typography></Stack></Button> })}</Stack><Paper variant="outlined" sx={{ mt: 1.5, p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}><Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'flex-start' }} spacing={1.5}><Box sx={{ minWidth: 0 }}><Stack direction="row" spacing={1} alignItems="center"><Typography sx={{ fontWeight: 800, fontSize: 15 }}>{activeDef.num} {activeDef.label}{activeState === 'redo' && <Box component="span" sx={{ ml: 1, fontSize: 11, fontWeight: 800, color: '#b56b11', bgcolor: '#fff7e8', border: '1px solid #f7dfac', borderRadius: 6, px: .8, py: .3 }}>⚠ 需重做</Box>}</Typography></Stack><Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>{activeCaption[active]}</Typography></Box>{action && <Button variant="contained" startIcon={action.busyKey && busy === action.busyKey ? <CircularProgress size={14} color="inherit" /> : undefined} onClick={action.onClick} disabled={busy !== null} sx={{ bgcolor: '#626ed1', flexShrink: 0 }}>{action.label}</Button>}</Stack><Box sx={{ mt: 2 }}>{renderDetail(active)}</Box></Paper><Divider sx={{ my: 4 }} /><Stack direction="row" justifyContent="space-between" alignItems="center"><SectionHeading eyebrow="记录 · 03" title="决策记录" detail="C-035 溯源账本——每个已接受决策的来源（可查可收回）。" /><Button size="small" variant="outlined" onClick={() => setShowHistory(v => !v)} sx={{ borderColor: '#e0e3ec', color: '#5c6477' }}>{showHistory ? '收起' : '展开'}</Button></Stack>{showHistory && <Stack spacing={1.2} sx={{ mt: 1.5 }}>{(proj?.review_queue?.decision_history ?? []).map((d) => <Paper key={d.id} variant="outlined" sx={{ px: 2, py: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontSize: 12.5, fontWeight: 700 }}>{d.proposal}<Box component="span" sx={{ ml: 1.5, fontWeight: 400, color: '#8a91a0' }}>{decisionActionLabels[d.action] ?? d.action}</Box></Typography><Typography variant="caption" color="text.secondary">来源：{d.origin === 'human' ? '人工确认' : d.origin === 'system_default' ? '系统默认' : d.origin} · {new Date(d.ts * 1000).toLocaleTimeString()}</Typography></Box></Stack></Paper>)}</Stack>}</Box>
}



// ── A-012 剧本工作台（Script Domain 控制台：Creative Intent → Script → Review）──
// 卡面文字全部由参数投影（C-039 §7：display.name 是唯一人工字段）；
// 标签表与后端 prompt_block._LABELS 保持一致的投影层（字段名唯一事实源是 Schema）。
const SCRIPT_LABELS: Record<string, Record<string, string>> = {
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
  // C-081（Phase 1-C）：Scene Card Voice 字段（不进 SCRIPT_GROUPS——属 Scene Design 非创作方向网格）
  voice_style: { warm: '亲切温暖', clear: '清晰专业', calm: '沉稳舒缓', energetic: '活力充沛' },
  voice_speed: { slow: '慢速', medium: '中速', fast: '快速' },
  voice_emotion: { neutral: '平静', calm: '沉稳', excited: '有感染力' },
}
const SCRIPT_GROUPS: [keyof typeof SCRIPT_LABELS, string][] = [
  ['audience_level', '受众'], ['tone', '语气'], ['pacing', '节奏'],
  ['hook_strategy', '钩子'], ['information_density', '密度'], ['sentence_style', '句式'],
  ['analogy', '类比'], ['example_frequency', '示例'],
  ['color_system', '配色'], ['typography', '字体'], ['layout', '构图'],
  ['motion_language', '动效'], ['illustration_style', '图示'],
  ['subtitle_style', '字幕'], ['transition_style', '转场'], ['bgm_direction', 'BGM'],
]
// M4-06B 生产链（C-047 ③）：audio → timeline → render → final（只投影 Artifact 事实）
const PROD_STAGES: { key: 'audio' | 'timeline' | 'render' | 'final'; label: string; icon: ReactNode }[] = [
  { key: 'audio', label: '配音', icon: <GraphicEqRounded /> },
  { key: 'timeline', label: '时间线', icon: <LayersRounded /> },
  { key: 'render', label: '章节渲染', icon: <VideoCameraBackRounded /> },
  { key: 'final', label: '出片', icon: <CheckCircleRounded /> },
]
const plabel = (field: string, value: string | boolean) => SCRIPT_LABELS[field]?.[String(value)] ?? String(value)

// M5-04（C-051）：Correction Review——人类可读类型映射（不暴露 patch_type 术语）
const CORR_TYPES: { key: 'subtitle_shift' | 'scene_duration_adjustment' | 'audio_boundary_alignment'; label: string; desc: string }[] = [
  { key: 'subtitle_shift', label: '字幕偏移', desc: '整句字幕平移（时长不变）' },
  { key: 'scene_duration_adjustment', label: '场景时长调整', desc: '章内重分配（audio 锚点不动）' },
  { key: 'audio_boundary_alignment', label: '边界对齐', desc: 'scene 起始对齐 boundary（end 不动）' },
]
const fmtTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}.${Math.round((s % 1) * 10)}`

type ScriptPreset = { preset_id: string; preset_version: number; source: string; display: { name: string }; narrative_direction: Record<string, string | boolean>; visual_direction: Record<string, string>; rendering_defaults: Record<string, string>; voice_direction?: { style?: string; speed?: string; emotion?: string } }
type ProductionStage = {
  done: boolean; version: number; stale: boolean
  content?: { timeline_ref?: { artifact: string; version: number }; composition?: { method: string; transition: string }; output?: { artifact: string; format: string }; duration?: number; chapters?: { chapter_id: string; render_ref: string }[] } | null
  chapters?: { chapter_id: string; audio_artifact: string; duration: number }[]
  updated_at?: number | null
}
type CorrectionView = {
  proposal_id: string
  patch_type: 'subtitle_shift' | 'scene_duration_adjustment' | 'audio_boundary_alignment'
  target: { track: string; item_ref: string }
  delta_sec: number
  before: { start: number; end: number }
  after: { start: number; end: number }
}
type TimelineView = {
  exists: boolean; version: number
  tracks: { type: string; items: { ref: string; start: number; end: number; text?: string | null }[] }[]
}
// M6-02（C-054）：Quality Dashboard——Report 是视图不拥有事实（只读投影）
type QualitySignalView = {
  signal_id: string
  signal_type: string
  severity: 'warning' | 'error'
  target: { artifact_type: string; ref: string }
  source_artifact: { type: string; version: number }
  generated_from: { type: string; version: number }[]
  evidence: Record<string, unknown>
}
type QualityReportView = {
  report_id: string
  report_version: string
  source_snapshot: { signals: { ref: string; version: number }[] }
  summary: { total: number; error: number; warning: number }
  groups: { signal_type: string; signals: string[] }[]
}
// M6-03（C-055）：AssistedProposal——候选修正提案（解释问题，不产生事实修改）
type AssistedProposalView = {
  proposal_id: string
  version: string
  proposal_type: string
  source_signal: string
  target: { artifact_type: string; artifact_ref: string }
  candidate_change: Record<string, unknown>
  evidence: Record<string, unknown>
  generated_from: { model: string }
  status: 'generated' | 'accepted_for_review' | 'dismissed'
}
// M7-01（C-057）：Production State Projection——Artifact Graph 状态的人类可读投影
type ProductionStateView = {
  projection_version: string
  workspace: string
  generated_at: string
  artifacts: {
    type: string; ref: string; version: string
    state: 'current' | 'stale' | 'missing' | 'unknown'
    stale_reason: { source: string; source_version: string } | null
  }[]
}
// M7-02（C-058）：Impact Report——影响范围解释性投影（不决定生产动作）
type ImpactReportView = {
  report_id: string
  impact_report_version: string
  source: { artifact: string; version: string }
  affected: { artifact: string; version: string; impact: 'direct' | 'transitive' }[]
  unaffected: { artifact: string; version: string }[]
}
// M7-03（C-059）：Regeneration Plan——生产恢复建议图（不执行/不批准/不修改）
type RegenerationPlanView = {
  plan_id: string
  plan_version: string
  source: { artifact: string; version: string }
  impact_report_ref: string
  steps: { order: number; action: string; target: string; reason: string }[]
  status: 'generated' | 'reviewed' | 'dismissed'
}
// M8-01（C-062）：AgentContext——Agent 可消费的治理世界视图（只引用不复制事实）
type AgentContextView = {
  context_version: string
  project: { workspace_id: string }
  production_state: { artifact: string; version: string }
  quality: { signals_ref: string[] }
  impact: { reports_ref: string[] }
  regeneration: { plans_ref: string[] }
  capabilities: { related: string[] }
  decision_log_ref: { latest: string }
}
// M8-02（C-064）：Explanation——生产事实解释（只解释不行动）
type ExplanationView = {
  explanation_version: string
  source_context: Record<string, unknown>
  subject: { artifact: string; version: string }
  cause: string[]
  evidence: { source: string; ref: string; detail: string }[]
  narrative: string
}
// M8-03（C-066）：AgentResponse——受治理生产审查的对话响应
type AgentResponseView = {
  response_version: string
  type: 'explanation' | 'summary' | 'context_view' | 'action_request' | 'modification_request'
  context_ref: Record<string, unknown>
  content: string
  related_refs: { source: string; ref: string; detail?: string }[]
}
type ChatMsg = { role: 'user' | 'assistant'; content: string; resp?: AgentResponseView }
type ScriptProj = {
  exists: boolean; workspace_dir: string
  preset: ScriptPreset | null
  generation_context: { input_source?: string; preset?: { id: string; version: number }; default_preset?: boolean } | null
  checkpoint: { pipeline_version?: string; stages: Record<string, string> } | null
  scenes?: { confirmed: number; total: number }
  consistency: { rule: string; node_id: string; message: string }[]
  review: { chapter_id: string; title: string; nodes: { id: string; hook: string; payoff: string; narration_text: string; visual_goal: string; shot_plan: string }[] }[]
  scene_plan: { chapters: { chapter_id: string; theme: string; steps: { step_id: string; title: string; type: string; scene?: { confirmed: boolean; type: string; purpose: string } | null }[] }[] } | null
  // P1 #3：Scene Proposal 待确认列表——真实状态派生（后端），GUI 不拥有本地事实
  pending_scene_proposals: { proposal_id: string; step_id?: string }[]
  production: { audio: ProductionStage; timeline: ProductionStage; render: ProductionStage; final: ProductionStage }
  corrections: { pending: CorrectionView[]; applied: string[] }
  timeline: TimelineView
  quality: { exists: boolean; report: QualityReportView | null; signals: QualitySignalView[]; proposals: AssistedProposalView[] }
}

// C-079（Phase 1-B）：顶部状态条——当前生产状态摘要（view only：hover 看来源 / click 定位；无执行动作）
function ProgressStrip({ summary }: { summary: ProductionProgressSummary }) {
  const items: { key: string; label: string; value: string; ready: boolean; note: string }[] = [
    { key: 'repository', label: 'Repository', value: summary.repository.ready ? '✓' : '—', ready: summary.repository.ready, note: '项目已被理解（输入源 + normalize done）' },
    { key: 'story', label: 'Story', value: summary.story.ready ? '✓' : '—', ready: summary.story.ready, note: 'Story Blueprint 已进入可生产状态（compile_storyboard done）' },
    { key: 'scenes', label: 'Scenes', value: `${summary.scenes.confirmed}/${summary.scenes.total}`, ready: summary.scenes.total > 0 && summary.scenes.confirmed === summary.scenes.total, note: '已确认场景 / 场景总数（Proposal 确认后进入生产链）' },
    { key: 'production', label: 'Production', value: summary.production.version ?? '—', ready: !!summary.production.version, note: '生产链版本（render 优先，timeline fallback）' },
    { key: 'final', label: 'Final', value: summary.final.ready ? '✓' : '—', ready: summary.final.ready, note: '最终产物（final_artifact 资产状态，非文件存在）' },
  ]
  return <Paper variant="outlined" sx={{ p: 1.2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', mb: 2, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1 }}>
    <Typography variant="caption" sx={{ color: '#8a91a0', fontWeight: 800, mr: .5, fontSize: 11 }}>生产进度</Typography>
    {items.map((it) => (
      <Tooltip key={it.key} title={it.note}>
        <Box onClick={() => document.getElementById(`ws-${it.key}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
          sx={{ px: 1.2, py: .5, borderRadius: 2, cursor: 'pointer', bgcolor: it.ready ? '#eaf8f1' : '#f3f5f8', color: it.ready ? '#16845b' : '#8a91a0', border: `1px solid ${it.ready ? '#cceedd' : '#e3e7ee'}`, display: 'flex', alignItems: 'center', gap: .6, '&:hover': { borderColor: '#8c96ed' } }}>
          <Typography sx={{ fontSize: 12, fontWeight: 800 }}>{it.label}</Typography>
          <Typography sx={{ fontSize: 12, fontWeight: 700 }}>{it.value}</Typography>
        </Box>
      </Tooltip>
    ))}
  </Paper>
}

// C-081（Phase 1-C）：字幕预览——timeline subtitle track 只读展示 + 条目定位（无编辑/无 Apply Patch）
function SubtitlePreview({ timeline }: { timeline: TimelineView }) {
  const [focus, setFocus] = useState<number | null>(null)
  const sub = timeline.tracks?.find((t) => t.type === 'subtitle')
  const items = sub?.items ?? []
  if (!timeline.exists || items.length === 0) return <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>timeline 生成后此处投影字幕（boundaries 派生，非 LLM）。</Typography>
  return <Stack spacing={.6} sx={{ maxHeight: 260, overflowY: 'auto', pr: 1 }}>
    {items.map((it, i) => (
      <Paper key={`${it.start}-${i}`} onClick={() => setFocus(i)} variant="outlined"
        sx={{ px: 1.4, py: .8, borderRadius: 2, cursor: 'pointer', borderColor: focus === i ? '#8c96ed' : '#e9ebf2', bgcolor: focus === i ? '#eef0ff' : '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2, '&:hover': { borderColor: '#8c96ed' } }}>
        <Typography variant="caption" sx={{ fontSize: 10.5, color: '#626ed1', fontWeight: 700, flexShrink: 0, width: 98 }}>{fmtTime(it.start)} – {fmtTime(it.end)}</Typography>
        <Typography variant="body2" sx={{ fontSize: 12, color: '#3f4659', flex: 1, minWidth: 0 }}>{it.text ?? it.ref}</Typography>
      </Paper>
    ))}
  </Stack>
}

function ScriptWorkspaceView({ emit }: { emit: (message: string, icon?: ReactNode) => void }) {
  const [proj, setProj] = useState<ScriptProj | null>(null)
  const [presets, setPresets] = useState<ScriptPreset[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [sourceFile, setSourceFile] = useState<File | null>(null)
  const [repoUrl, setRepoUrl] = useState('')
  const [createPreset, setCreatePreset] = useState('')
  // C-086-B：Import Job 可观察性——阶段来自真实执行状态（后端派生），
  // 前端只轮询展示；已耗时前端本地计时（从提交时刻起）
  const [job, setJob] = useState<{ status: string; stage_index: number; stage_total: number; stage_label: string } | null>(null)
  const [jobStartAt, setJobStartAt] = useState<number | null>(null)
  const [jobTick, setJobTick] = useState(0)
  const jobTimer = useRef<ReturnType<typeof setInterval> | null>(null)
  const jobPoll = useRef<ReturnType<typeof setInterval> | null>(null)
  const [changeOpen, setChangeOpen] = useState(false)
  const [candidate, setCandidate] = useState<ScriptPreset | null>(null)
  const [handoffOpen, setHandoffOpen] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  // C-086-B：Import Job 已耗时（前端本地计时；jobTick 驱动秒级刷新）
  const fmtJobElapsed = (start: number | null) => {
    if (!start) return '00:00'
    const s = Math.floor((Date.now() - start) / 1000)
    return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
  }
  // M5-04（C-051）：Correction Session = 前端 draft state（未确认不成为系统事实）
  const [corrOpen, setCorrOpen] = useState(false)
  const [corrType, setCorrType] = useState<CorrectionView['patch_type']>('subtitle_shift')
  const [corrTarget, setCorrTarget] = useState('')
  const [corrDelta, setCorrDelta] = useState(0)
  const [corrPreview, setCorrPreview] = useState<{ before: { start: number; end: number }; after: { start: number; end: number }; base_version: number } | null>(null)
  // M6-02（C-054）：Quality Dashboard——Open Context 只查看 signal 证据（不产生事实）
  const [qcContext, setQcContext] = useState<QualitySignalView | null>(null)
  // M7-01（C-057）：Production State 投影（只读；独立拉取，不塞 workspace 轮询）
  const [prodState, setProdState] = useState<ProductionStateView | null>(null)
  // M7-02（C-058）：Impact 对话框（解释性视图，无执行动作）
  const [impactReport, setImpactReport] = useState<ImpactReportView | null>(null)
  // M7-03（C-059）：Regeneration Plan 对话框（生产恢复建议图，无执行动作）
  const [planReport, setPlanReport] = useState<RegenerationPlanView | null>(null)
  // M8-01（C-062）：AgentContext Inspector——未来 Agent 的"眼睛"（只读引用）
  const [agentCtx, setAgentCtx] = useState<AgentContextView | null>(null)
  // M8-02（C-064）：Explanation 对话框（生产事实解释，无 action/recommendation）
  const [explanation, setExplanation] = useState<ExplanationView | null>(null)
  // M8-03（C-065~067）：Production Assistant 会话（前端 state，关闭即丢——F6/F7）
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [chatInput, setChatInput] = useState('')
  // C-076：系统内部 · Developer View（隐藏证明层，非删除）
  const [devOpen, setDevOpen] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const load = useCallback(async () => {
    try { const r = await fetch(`${BACKEND}/api/script/workspace`); if (r.ok) setProj(await r.json()) } catch { /* 后端不可达 */ }
  }, [])
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [load])
  // 预设列表挂载即加载（创建对话框与更换预设共用）
  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(`${BACKEND}/api/script/presets`)
        if (r.ok) setPresets((await r.json()).presets)
      } catch { /* 后端不可达 */ }
    })()
  }, [])

  const openChange = async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/presets`)
      if (r.ok) { setPresets((await r.json()).presets); setChangeOpen(true); setCandidate(null) }
    } catch { setNotice('后端不可达：预设列表加载失败') }
  }

  const createWs = async () => {
    if (!sourceFile && !repoUrl.trim()) return
    setBusy('create')
    setJob(null)
    setJobStartAt(Date.now())
    setJobTick(0)
    const fd = new FormData()
    if (sourceFile) fd.append('file', sourceFile)
    if (repoUrl.trim()) fd.append('repo_url', repoUrl.trim())
    if (createPreset) fd.append('preset', createPreset)
    // C-086-B：轮询 import_job（阶段来自后端 checkpoint 派生——不模拟进度）
    jobPoll.current = setInterval(async () => {
      try {
        const r = await fetch(`${BACKEND}/api/script/workspace`)
        const j = await r.json()
        if (j.import_job) setJob(j.import_job)
      } catch { /* 轮询失败忽略 */ }
    }, 3000)
    jobTimer.current = setInterval(() => setJobTick((t) => t + 1), 1000)
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace`, { method: 'POST', body: fd })
      const j = await r.json()
      if (j.exists) { setCreateOpen(false); setSourceFile(null); setCreatePreset('') }
      else setNotice(j.error ?? '创建工作区失败')
    } catch { setNotice('后端不可达：创建工作区失败') }
    if (jobPoll.current) clearInterval(jobPoll.current)
    if (jobTimer.current) clearInterval(jobTimer.current)
    setJob(null); setJobStartAt(null)
    setBusy(null); load()
  }

  const applyPreset = async (presetId: string, label: string) => {
    setBusy('preset')
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace/preset`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preset_id: presetId }),
      })
      const j = await r.json()
      if (j.exists) { setChangeOpen(false); setCandidate(null); setNotice(`${label} 已应用——脚本候选已重新生成`) }
      else setNotice(j.error ?? '换预设失败')
    } catch { setNotice('后端不可达：换预设失败') }
    setBusy(null); load()
  }

  const resume = async () => {
    setBusy('resume')
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace/resume`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) setNotice(j.error ?? '恢复失败')
    } catch { setNotice('后端不可达：恢复失败') }
    setBusy(null); load()
  }

  // ── M4-06B（C-047）：GUI 只发动作，runtime 在服务端（薄壳）──
  const composeFinal = async () => {
    setBusy('compose')
    try {
      const r = await fetch(`${BACKEND}/api/script/compose`, { method: 'POST' })
      const j = await r.json()
      if (j.exists) setNotice('最终视频已生成（final_artifact 已注册）')
      else setNotice(j.error ?? '合成失败')
    } catch { setNotice('后端不可达：合成失败') }
    setBusy(null); load()
  }
  // C-076 Phase 7 铺平：媒体生产链执行（audio → timeline → render；checkpoint done skip）
  const genChain = async () => {
    setBusy('genChain')
    try {
      const r = await fetch(`${BACKEND}/api/script/production/generate`, { method: 'POST' })
      const j = await r.json()
      if (j.exists) setNotice(`生产链已生成（${j.chain_result?.executed?.join(' → ') || 'done skip'}）——下一步：生成最终视频`)
      else setNotice(j.error ?? '生产链生成失败')
    } catch { setNotice('后端不可达：生产链生成失败') }
    setBusy(null); load()
  }
  // C-083 P1-2：Produce Video（UI 合并 audio→timeline→render→compose，不改 runtime）
  const produceVideo = async () => {
    setBusy('genChain')
    try {
      const r = await fetch(`${BACKEND}/api/script/production/generate`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) { setNotice(j.error ?? '生产链生成失败'); setBusy(null); return }
      const c = await fetch(`${BACKEND}/api/script/compose`, { method: 'POST' })
      const jc = await c.json()
      if (jc.exists) setNotice('最终视频已生成（audio → timeline → render → compose 全链完成）')
      else setNotice(jc.error ?? '合成失败')
    } catch { setNotice('后端不可达：视频生产失败') }
    setBusy(null); load()
  }
  // C-083 Modification Loop：Change Proposal → Approval → Regeneration
  type ModificationProposalView = {
    proposal_id: string; status: string
    target: { level: string; ref: string; label: string }
    change_intent: string; operation: string; reason: string
    candidate: Record<string, string>
    expected_impact: { scenes: string[]; timeline_sec: string[]; voice_regeneration: boolean; artifacts_stale: string[] }
  }
  const [modProp, setModProp] = useState<ModificationProposalView | null>(null)
  const [modOpen, setModOpen] = useState(false)
  const openModification = async () => {
    const intent = [...chat].reverse().find((m) => m.role === 'user')?.content ?? ''
    if (!intent) { setNotice('先输入修改意图（如：把 Agent 部分讲浅一点）'); return }
    setBusy('modPropose')
    try {
      const r = await fetch(`${BACKEND}/api/script/modification/propose`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ intent }) })
      const j = await r.json()
      if (j.ok) { setModProp(j.proposal); setModOpen(true) }
      else if (j.unresolved) setNotice(`未定位到修改目标——请指定修改范围，例如：第 3 章 / Scene 12 / "Agent Boundary"`)
      else setNotice(j.error ?? 'Change Proposal 生成失败')
    } catch { setNotice('后端不可达：Change Proposal 失败') }
    setBusy(null)
  }
  const approveModification = async () => {
    if (!modProp) return
    setBusy('modApprove')
    try {
      const r = await fetch(`${BACKEND}/api/script/modification/${modProp.proposal_id}/approve`, { method: 'POST' })
      const j = await r.json()
      if (j.exists) {
        setProj(j)  // 响应即投影——timeline vN+1 / artifact 状态立即一致
        setNotice('修改已批准并应用（script v' + (j.modification_accept?.version ?? '?') + '）——正在重新生成…')
        emit(`修改已批准——script v${j.modification_accept?.version ?? '?'}，正在重新生成…`)
        setModOpen(false); setModProp(null)
        await produceVideo()  // Regeneration：复用既有生产链
      } else setNotice(j.error ?? '批准失败')
    } catch { setNotice('后端不可达：批准失败') }
    setBusy(null)
  }
  // C-042 Handoff 桥接（Phase 7 铺平）：scene_plan → Scene Proposal → Human Accept
  // P1 #3：待确认列表从 projection 派生（真实状态），不拥有本地事实——
  // Accept 后响应投影即时更新（列表消失）；reload 后 state identical
  const sceneProps = (proj?.pending_scene_proposals ?? []).map((p) => ({ proposal_id: p.proposal_id, step_id: p.step_id ?? '' }))
  const genSceneProposals = async () => {
    setBusy('sceneProp')
    try {
      const r = await fetch(`${BACKEND}/api/script/scenes/propose`, { method: 'POST' })
      const j = await r.json()
      if (j.scene_handoff) {
        setProj(j)  // 响应即投影——pending_scene_proposals 立即列出
        setNotice(`Scene Proposals 已创建：${j.scene_handoff.created.length} 个待确认（${j.scene_handoff.skipped.length} 个已确认）`)
        emit(`Scene Proposals 已创建：${j.scene_handoff.created.length} 个待确认（${j.scene_handoff.skipped.length} 个已确认）`)
      } else setNotice(j.error ?? 'Scene Proposal 失败')
    } catch { setNotice('后端不可达：Scene Proposal 失败') }
    setBusy(null)
  }
  const acceptSceneProp = async (proposalId: string, stepId: string) => {
    setBusy('sceneAcc')
    try {
      const r = await fetch(`${BACKEND}/api/script/scenes/${proposalId}/accept`, { method: 'POST' })
      const j = await r.json()
      if (j.scene_accept) {
        setProj(j)  // 响应即投影——列表项消失 + 场景卡已确认
        setNotice(`${stepId} 已确认（scene 资产 v${j.scene_accept.version}）——可运行生产链`)
        emit(`Scene ${stepId} 已确认（scene 资产 v${j.scene_accept.version}）`)
      } else setNotice(j.error ?? '确认失败')
    } catch { setNotice('后端不可达：确认失败') }
    setBusy(null)
  }
  const openFinalFolder = async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/open-folder`, { method: 'POST' })
      const j = await r.json()
      if (!j.ok) setNotice(j.error ?? '打开文件夹失败')
    } catch { setNotice('后端不可达：打开文件夹失败') }
  }

  // ── M5-04（C-051）：Correction Review——GUI 只发意图，runtime 在服务端 ──
  const corrTrackItems = (() => {
    const t = proj?.timeline?.tracks?.find((tr) => tr.type === (corrType === 'subtitle_shift' ? 'subtitle' : 'scene'))
    return t?.items ?? []
  })()
  const runCorrPreview = async () => {
    if (!corrTarget) return
    setBusy('corrPreview')
    try {
      const r = await fetch(`${BACKEND}/api/script/correction/preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ patch_type: corrType, target: { track: corrType === 'subtitle_shift' ? 'subtitle' : 'scene', item_ref: corrTarget }, delta_sec: corrDelta }),
      })
      const j = await r.json()
      if (j.ok) setCorrPreview(j)
      else setNotice(j.error ?? '预览失败')
    } catch { setNotice('后端不可达：预览失败') }
    setBusy(null)
  }
  const createCorrection = async () => {
    if (!corrTarget || !corrPreview) return
    setBusy('corrCreate')
    try {
      const r = await fetch(`${BACKEND}/api/script/correction/propose`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ patch_type: corrType, target: { track: corrType === 'subtitle_shift' ? 'subtitle' : 'scene', item_ref: corrTarget }, delta_sec: corrDelta }),
      })
      const j = await r.json()
      if (j.exists) { setCorrOpen(false); setCorrPreview(null); setNotice('修正提案已创建——确认后应用为 Timeline vN+1') }
      else setNotice(j.error ?? '创建修正提案失败')
    } catch { setNotice('后端不可达：创建修正提案失败') }
    setBusy(null); load()
  }
  const decideCorrection = async (proposalId: string, accept: boolean) => {
    setBusy('corrDecide')
    try {
      const r = await fetch(`${BACKEND}/api/script/correction/${accept ? 'confirm' : 'reject'}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ proposal_id: proposalId }),
      })
      const j = await r.json()
      if (j.exists) {
        setProj(j)  // 响应即投影——correction 消费链 / timeline 版本立即一致
        setNotice(accept ? '修正已应用——Timeline vN+1，render/final 失效' : '修正已拒绝')
        emit(accept ? '修正已应用——Timeline vN+1，render/final 失效' : '修正已拒绝')
      } else setNotice(j.error ?? (accept ? '应用失败' : '拒绝失败'))
    } catch { setNotice('后端不可达') }
    setBusy(null)
  }
  // M6-02（C-054）：质量采集 = collect + report（动作薄壳；观察层不改 Artifact）
  const collectQuality = async () => {
    setBusy('quality')
    try {
      const r = await fetch(`${BACKEND}/api/script/quality/collect`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) setNotice(j.error ?? '质量采集失败')
    } catch { setNotice('后端不可达：质量采集失败') }
    setBusy(null); load()
  }
  // M6-03（C-055）：候选生成（确定性模板，无 LLM）+ 状态转变
  const genCandidates = async () => {
    setBusy('candGen')
    try {
      const r = await fetch(`${BACKEND}/api/script/quality/candidates`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) setNotice(j.error ?? '生成候选失败')
    } catch { setNotice('后端不可达：生成候选失败') }
    setBusy(null); load()
  }
  const decideProposal = async (proposalId: string, review: boolean) => {
    setBusy('candDecide')
    try {
      const r = await fetch(`${BACKEND}/api/script/quality/proposals/${proposalId}/${review ? 'review' : 'dismiss'}`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) setNotice(j.error ?? (review ? '标记审查失败' : '忽略失败'))
    } catch { setNotice('后端不可达') }
    setBusy(null); load()
  }
  // C-055 ⑤⑥：候选 → M5 Correction Review 桥接——预填 target/delta，
  // 用户仍走 Preview → Create → Confirm 全链（F2：Human 唯一决策来源）
  const reviewProposal = (p: AssistedProposalView) => {
    if (p.proposal_type === 'subtitle_shift_candidate') {
      setCorrType('subtitle_shift'); setCorrTarget(p.target.artifact_ref)
      setCorrDelta(Number(p.candidate_change.delta ?? 0))
    } else if (p.proposal_type === 'scene_duration_adjustment_candidate') {
      setCorrType('scene_duration_adjustment'); setCorrTarget(p.target.artifact_ref)
      setCorrDelta(0)
    } else return
    setCorrPreview(null); setCorrOpen(true)
    decideProposal(p.proposal_id, true)
  }
  const proposalDesc = (p: AssistedProposalView) => {
    if (p.proposal_type === 'subtitle_shift_candidate') return `发现字幕可能偏移 ${p.candidate_change.delta}s（对齐 boundary）`
    if (p.proposal_type === 'scene_duration_adjustment_candidate') return '场景空窗——需人工确定延长时长'
    if (p.proposal_type === 'regenerate_suggestion') return '下游产物基于旧事实——建议重新生成'
    return p.proposal_type
  }
  const proposalStatusLabel: Record<string, string> = { generated: '待处理', accepted_for_review: '审查中', dismissed: '已忽略' }
  // M7-01（C-057）：生产状态投影（只读 GET；无执行端点——F5）
  const fetchProdState = async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/production/state`)
      if (r.ok) setProdState(await r.json())
    } catch { /* 后端不可达 */ }
  }
  useEffect(() => { if (proj?.exists) fetchProdState() }, [proj?.exists])
  // M7-02（C-058）：Impact 分析（source = timeline，当前 stale 源；只解释不执行）
  const runImpact = async () => {
    setBusy('impact')
    try {
      const r = await fetch(`${BACKEND}/api/script/production/impact/analyze`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source_artifact: { type: 'timeline', ref: 'timeline' } }),
      })
      const j = await r.json()
      if (j.report_id) setImpactReport(j)
      else setNotice(j.error ?? '影响分析失败')
    } catch { setNotice('后端不可达：影响分析失败') }
    setBusy(null)
  }
  // M7-03（C-059）：Regeneration Plan（引用最新 Impact Report；不执行/不批准）
  const runPlan = async () => {
    setBusy('plan')
    try {
      const ir = await fetch(`${BACKEND}/api/script/production/impact`)
      const reports = (await ir.json()).reports
      if (!reports?.length) { setNotice('先执行影响分析（View Impact）——Plan 输入引用 Impact Report（C-059 ③）。'); setBusy(null); return }
      const ref = reports[reports.length - 1].report_id
      const r = await fetch(`${BACKEND}/api/script/production/plan`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ impact_report_ref: ref, source_change: { artifact: 'timeline' } }),
      })
      const j = await r.json()
      if (j.plan_id) setPlanReport(j)
      else setNotice(j.error ?? '计划生成失败')
    } catch { setNotice('后端不可达：计划生成失败') }
    setBusy(null)
  }
  // M8-01（C-062）：Context build（确定性聚合，无 LLM；只读投影）
  const buildAgentCtx = async () => {
    setBusy('ctx')
    try {
      const r = await fetch(`${BACKEND}/api/agent/context/build`, { method: 'POST' })
      const j = await r.json()
      if (j.context_version) setAgentCtx(j)
      else setNotice(j.error ?? 'Context build 失败')
    } catch { setNotice('后端不可达：Context build 失败') }
    setBusy(null)
  }
  useEffect(() => { if (proj?.exists) {
    (async () => {
      try { const r = await fetch(`${BACKEND}/api/agent/context`); if (r.ok) { const j = await r.json(); if (j?.context_version) setAgentCtx(j) } } catch { /* 后端不可达 */ }
    })()
  } }, [proj?.exists])
  // M8-02（C-064）：生产事实解释（确定性模板，无 LLM；只解释不行动）
  const runExplanation = async (subject: string) => {
    setBusy('explain')
    try {
      const r = await fetch(`${BACKEND}/api/agent/explain`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ subject }),
      })
      const j = await r.json()
      if (j.explanation_version) setExplanation(j)
      else setNotice(j.error ?? '解释失败')
    } catch { setNotice('后端不可达：解释失败') }
    setBusy(null)
  }
  // M8-03（C-065~067）：对话——无状态（不持久化）；action_request 只进治理 UI
  const sendMessage = async () => {
    const msg = chatInput.trim()
    if (!msg || busy !== null) return
    setChatInput('')
    setChat((c) => [...c, { role: 'user', content: msg }])
    setBusy('chat')
    try {
      const r = await fetch(`${BACKEND}/api/agent/conversation`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: msg }),
      })
      const j = await r.json()
      if (j.response_version) setChat((c) => [...c, { role: 'assistant', content: j.content, resp: j }])
      else setChat((c) => [...c, { role: 'assistant', content: j.error ?? '请求失败' }])
    } catch { setChat((c) => [...c, { role: 'assistant', content: '后端不可达' }]) }
    setBusy(null)
  }
  // M7-04（C-060）：人工授权门——approval 创建 + 批准/拒绝（F3 user only）
  const decidePlan = async (planId: string, approve: boolean) => {
    setBusy(approve ? 'approve' : 'reject')
    try {
      const c = await fetch(`${BACKEND}/api/script/production/approval`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan_id: planId }),
      })
      const cj = await c.json()
      if (!cj.approval_id) { setNotice(cj.error ?? '创建 approval 失败'); setBusy(null); return }
      const r = await fetch(`${BACKEND}/api/script/production/approval/${cj.approval_id}/${approve ? 'approve' : 'reject'}`, { method: 'POST' })
      const j = await r.json()
      if (approve && j.status === 'approved') {
        setNotice(`Approval Created: ${cj.approval_id} → 已批准并触发既有 runtime（${j.executed.map((e) => e.action).join(' · ')}${j.skipped?.length ? ` · ${j.skipped.length} skipped（unknown capability）` : ''}）`)
        setPlanReport(null)
      } else if (!approve && j.status === 'rejected') {
        setNotice(`Approval Created: ${cj.approval_id} → 已拒绝（不产生任何变更）`)
        setPlanReport(null)
      } else setNotice(j.error ?? (approve ? '批准失败' : '拒绝失败'))
    } catch { setNotice('后端不可达') }
    setBusy(null); load()
  }

  // Intent Diff：当前预设 vs 候选预设（字段差投影，非第二事实源）
  const diffRows = (() => {
    if (!proj?.preset || !candidate) return []
    const rows: { field: string; label: string; from: string; to: string }[] = []
    const pairs: [keyof ScriptPreset, string][] = [
      ['narrative_direction', '口播'], ['visual_direction', '视觉'], ['rendering_defaults', '渲染'],
    ]
    for (const [group, label] of pairs) {
      const a = proj.preset[group] as Record<string, string | boolean>
      const b = candidate[group] as Record<string, string | boolean>
      for (const f of Object.keys(a)) {
        if (String(a[f]) !== String(b[f])) {
          rows.push({ field: f, label, from: plabel(f, a[f]), to: plabel(f, b[f]) })
        }
      }
    }
    return rows
  })()

  const stageLabels: Record<string, string> = { normalize: '归一化', plan_axes: '三轴规划', compile_storyboard: '分镜编译', audio_generate: '音频生成', timeline_assembly: '时间线组装', render_execution: '章节渲染', composition: '合成' }
  const stageState = (st: string | Record<string, string>): 'done' | 'running' => {
    if (st === 'done') return 'done'
    if (typeof st === 'object') return Object.values(st).every((v) => v === 'done') ? 'done' : 'running'
    return 'running'
  }
  const allDone = proj?.checkpoint && ['normalize', 'plan_axes', 'compile_storyboard'].every((s) => proj.checkpoint?.stages[s] === 'done')

  return <Box>
    <SectionHeading eyebrow="A-012 · Script Domain" title="Production Workspace" detail="Production Cockpit——从项目到视频的生产驾驶舱（Source / Story / Production + Assistant）" action={<Stack direction="row" spacing={1}>{proj?.exists ? <><Button variant="outlined" onClick={resume} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'resume' ? '恢复中…' : '恢复'}</Button><Button variant="outlined" onClick={openChange} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>更换预设</Button><Button variant="outlined" startIcon={<SmartToyRounded />} onClick={() => setDevOpen(true)} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>系统内部</Button></> : <Button variant="contained" onClick={() => setCreateOpen(true)} startIcon={<AddPhotoAlternateRounded />} disabled={busy !== null} sx={{ bgcolor: '#626ed1' }}>创建工作区</Button>}</Stack>} />
    {notice && <Alert icon={<WarningAmberRounded fontSize="small" />} severity="info" onClose={() => setNotice(null)} sx={{ mb: 2, borderRadius: 2.5 }}>{notice}</Alert>}
    {proj?.exists && <ProgressStrip summary={deriveProgress(proj)} />}

    {!proj?.exists && <Paper variant="outlined" sx={{ p: 3, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}>
      <Typography sx={{ fontWeight: 800 }}>尚未创建剧本工作区</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: .6, lineHeight: 1.7 }}>上传素材并选择创作方向预设（CreativePreset），系统将运行 normalize → plan_axes → compile_storyboard 全链。</Typography>
    </Paper>}

    {proj?.exists && <>
      {/* ── C-076 Production Cockpit：三栏（Source / Story / Production）+ 常驻 Assistant ── */}
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '250px minmax(0,1fr) minmax(0,1fr) 300px' }, gap: 2, alignItems: 'start', mt: 2 }}>

        {/* ═══ Source 栏：AI 理解的项目 ═══ */}
        <Box id="ws-repository" sx={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Typography sx={{ fontWeight: 800 }}>Source</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3, mb: 1.2 }}>输入源 · AI 理解的项目（M1 投影）</Typography>
            <Paper variant="outlined" sx={{ px: 1.6, py: 1.4, borderRadius: 2.5, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}>
              <Typography sx={{ fontSize: 13, fontWeight: 800, color: '#3f4659', wordBreak: 'break-all' }}>{proj.generation_context?.input_source ?? '—'}</Typography>
              <Stack direction="row" spacing={.8} sx={{ mt: .8 }} flexWrap="wrap" useFlexGap>
                {proj.generation_context?.default_preset && <Chip size="small" label="系统默认" sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10 }} />}
                {proj.generation_context?.preset?.id && <Chip size="small" label={`${proj.generation_context.preset.id}@${proj.generation_context.preset.version ?? '—'}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10 }} />}
              </Stack>
            </Paper>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>意图事实：runtime/generation_context.json（A-011 运行态，只读投影）</Typography>
          </Paper>

          {/* 创作方向（Preset 参数投影，原 ②） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
              <Stack direction="row" spacing={1} alignItems="center">
                <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>创作方向 · {proj.preset?.display.name ?? '—'}</Typography>
                <StatusChip label={`${proj.preset?.source ?? ''} · v${proj.preset?.preset_version ?? '?'}`} tone="info" />
              </Stack>
              <Button size="small" variant="outlined" onClick={openChange} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5 }}>Change Preset</Button>
            </Stack>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.2 }}>卡面文字全部由参数投影——文案派生，无独立描述字段（C-039 §7）。</Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(110px, 1fr))', gap: .8 }}>
              {SCRIPT_GROUPS.map(([field, label]) => {
                const value = (proj.preset as unknown as Record<string, Record<string, string | boolean>> | null)
                  ?.narrative_direction?.[field] ?? (proj.preset as unknown as Record<string, Record<string, string | boolean>>)?.visual_direction?.[field]
                  ?? (proj.preset as unknown as Record<string, Record<string, string | boolean>>)?.rendering_defaults?.[field]
                return <Paper key={field} variant="outlined" sx={{ px: 1.1, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}><Typography sx={{ fontSize: 10, color: '#8a91a0', fontWeight: 700 }}>{label}</Typography><Typography sx={{ fontSize: 12, fontWeight: 700, color: '#3f4659' }}>{plabel(field, value ?? '')}</Typography></Paper>
              })}
            </Box>
          </Paper>
        </Box>

        {/* ═══ Story 栏：Story Blueprint ═══ */}
        <Box id="ws-story" sx={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
          {/* Story Blueprint（原 ③ 脚本审阅，C-076：Story 不叫 Script） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
              <Box><Typography sx={{ fontWeight: 800 }}>Story Blueprint</Typography><Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>章节结构（hook → 口播 → 画面）——只读投影，修改必须走 Proposal（M3 冻结）。</Typography></Box>
              <Tooltip title="修订经 Proposal 链路（A-007 / C-031）"><Button size="small" variant="outlined" startIcon={<EditNoteRounded />} onClick={() => setNotice('修订请求经 Proposal 链路（A-007）：在 Story 提出修改意图，经候选生成与确认后落为版本。')} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Request Revision</Button></Tooltip>
            </Stack>
            {(proj.review ?? []).length === 0 ? <Typography variant="body2" color="text.secondary">尚无章节——创建工作区后此处投影章节、钩子与口播。</Typography>
              : <Stack spacing={1.6}>{proj.review.map((ch) => <Paper key={ch.chapter_id} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e9ebf2' }}>
                <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>{ch.chapter_id} · {ch.title}</Typography>
                <Stack spacing={1} sx={{ mt: 1 }}>{ch.nodes.map((n) => <Box key={n.id} sx={{ borderLeft: '3px solid #e3e7f2', pl: 1.4 }}>
                  {n.hook && <Typography sx={{ fontSize: 12, color: '#5264c8', fontWeight: 700 }}>钩子 · {n.hook}</Typography>}
                  {n.payoff && <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>payoff · {n.payoff}</Typography>}
                  <Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', mt: .3 }}>{n.narration_text}</Typography>
                  {n.visual_goal && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>画面 · {n.visual_goal}{n.shot_plan ? ` — ${n.shot_plan}` : ''}</Typography>}
                </Box>)}</Stack>
              </Paper>)}</Stack>}
          </Paper>

          {/* Intent Check（原 ④） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Typography sx={{ fontWeight: 800 }}>Intent Check</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.2 }}>意图 vs 产出的规则冲突（C-033：无评分，仅规则检查）。</Typography>
            {(proj.consistency ?? []).length === 0 ? <Typography variant="body2" color="text.secondary">无冲突——生成与创作意图一致。</Typography>
              : <Stack spacing={1}>{proj.consistency.map((f, i) => <Paper key={i} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#f7dfac', bgcolor: '#fffaf0' }}>
                <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1}>
                  <Box sx={{ minWidth: 0 }}><Stack direction="row" spacing={.8} alignItems="center"><WarningAmberRounded sx={{ fontSize: 15, color: '#b56b11' }} /><Typography sx={{ fontSize: 12.5, fontWeight: 800, color: '#8a5a10' }}>{f.rule}</Typography><Typography variant="caption" color="text.secondary">{f.node_id}</Typography></Stack><Typography variant="body2" sx={{ fontSize: 12.5, color: '#5c5240', mt: .3 }}>{f.message}</Typography></Box>
                  <Button size="small" variant="outlined" onClick={() => applyPreset(proj.preset?.preset_id ?? '', '重新生成')} disabled={busy !== null} sx={{ flexShrink: 0, borderColor: '#e0c98f', color: '#8a5a10' }}>{busy === 'preset' ? '重跑中…' : '重新生成'}</Button>
                </Stack>
              </Paper>)}</Stack>}
          </Paper>

          {/* Scenes（原 ⑤ Scene Handoff → Scene 卡，C-076：Scene Card 产品化 + C-042 桥接） */}
          <Paper id="ws-scenes" variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
              <Box><Typography sx={{ fontWeight: 800 }}>Scenes</Typography><Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>场景卡（Visual / Voice / Status）——Proposal 确认后才进入生产链（C-042）。</Typography></Box>
              <Button size="small" variant="contained" startIcon={busy === 'sceneProp' ? <CircularProgress size={13} color="inherit" /> : <VideoCameraBackRounded />} onClick={genSceneProposals} disabled={busy !== null || !allDone} sx={{ bgcolor: '#626ed1' }}>{busy === 'sceneProp' ? '生成中…' : 'Generate Scene Proposal'}</Button>
            </Stack>
            {sceneProps.length > 0 && <Stack spacing={.8} sx={{ mb: 1.2 }}>
              {sceneProps.map((p) => (
                <Paper key={p.proposal_id} variant="outlined" sx={{ px: 1.4, py: 1, borderRadius: 2.5, borderColor: '#f7dfac', bgcolor: '#fffaf0', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <Chip size="small" label="待确认" sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10 }} />
                  <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659' }}>{p.step_id}</Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ ml: 'auto' }}>scene 资产待创建</Typography>
                  <Button size="small" variant="contained" startIcon={busy === 'sceneAcc' ? <CircularProgress size={12} color="inherit" /> : <CheckRounded />} onClick={() => acceptSceneProp(p.proposal_id, p.step_id)} disabled={busy !== null} sx={{ bgcolor: '#16845b', fontSize: 11.5 }}>Accept</Button>
                </Paper>
              ))}
            </Stack>}
            {proj.scene_plan ? <Stack spacing={1.1}>{proj.scene_plan.chapters.map((ch) => (
              <Box key={ch.chapter_id}>
                <Typography sx={{ fontSize: 12.5, fontWeight: 800, color: '#5264c8', mb: .5 }}>{ch.chapter_id} · {ch.theme}</Typography>
                <Stack spacing={.6}>
                  {ch.steps.map((s) => {
                    const vd = proj.preset?.voice_direction
                    const vis = proj.preset?.visual_direction
                    return (
                      <Paper key={s.step_id} variant="outlined" sx={{ px: 1.4, py: 1.2, borderRadius: 2, borderColor: s.scene?.confirmed ? '#cceedd' : '#e9ebf2', bgcolor: s.scene?.confirmed ? '#f6fcf8' : '#fafbfe' }}>
                        <Stack direction="row" spacing={1} alignItems="center">
                          <Chip size="small" label={s.type} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 9.5 }} />
                          <Typography sx={{ fontSize: 12, fontWeight: 700, color: '#3f4659', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 220 }}>{s.step_id} · {s.title}</Typography>
                          <Chip size="small" label={s.scene?.confirmed ? '已确认' : '待确认'} sx={{ ml: 'auto', bgcolor: s.scene?.confirmed ? '#eaf8f1' : '#f3f5f8', color: s.scene?.confirmed ? '#16845b' : '#8a91a0', fontWeight: 700, fontSize: 9.5 }} />
                        </Stack>
                        <Stack direction="row" spacing={1.8} sx={{ mt: .8, flexWrap: 'wrap' }} useFlexGap>
                          <Typography variant="caption" sx={{ fontSize: 10.5, color: '#6b7280' }}>Visual：<Box component="span" sx={{ fontWeight: 700, color: '#3f4659' }}>{s.scene ? `${sceneTypeLabels[s.scene.type] ?? s.scene.type}${vis?.illustration_style ? ` · ${plabel('illustration_style', vis.illustration_style)}` : ''}` : '—'}</Box></Typography>
                          <Typography variant="caption" sx={{ fontSize: 10.5, color: '#6b7280' }}>Voice：<Box component="span" sx={{ fontWeight: 700, color: '#3f4659' }}>{vd?.style ? `${plabel('voice_style', vd.style)}${vd.speed ? ` · ${plabel('voice_speed', vd.speed)}` : ''}${vd.emotion ? ` · ${plabel('voice_emotion', vd.emotion)}` : ''}` : '—'}</Box></Typography>
                          <Typography variant="caption" sx={{ fontSize: 10.5, color: '#6b7280' }}>Status：<Box component="span" sx={{ fontWeight: 700, color: s.scene?.confirmed ? '#16845b' : '#8a91a0' }}>{s.scene?.confirmed ? `Confirmed · ${sceneTypeLabels[s.scene.type] ?? s.scene.type}` : 'Inherited from Preset · 待 Proposal 确认'}</Box></Typography>
                        </Stack>
                        {s.scene?.purpose && <Typography variant="caption" sx={{ display: 'block', mt: .6, fontSize: 10.5, color: '#8a91a0', lineHeight: 1.5 }}>意图：{s.scene.purpose}</Typography>}
                      </Paper>
                    )
                  })}
                </Stack>
              </Box>
            ))}</Stack> : <Typography variant="body2" color="text.secondary">分镜编译完成后此处投影场景卡（Visual / Voice / Status）。</Typography>}
          </Paper>
        </Box>

        {/* ═══ Production 栏 ═══ */}
        <Box id="ws-production" sx={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
          {/* 媒体生产链（原 ⑥：audio → timeline → render → final） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
              <Box><Typography sx={{ fontWeight: 800 }}>Media Production</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>audio → timeline → render → final——状态来自 Artifact 版本边（只读投影，GUI 不重新计算事实）。</Typography></Box>
              <Button size="small" variant="outlined" startIcon={busy === 'genChain' ? <CircularProgress size={12} color="inherit" /> : <PlayArrowRounded />} onClick={produceVideo} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'genChain' ? '生产中…' : 'Produce Video'}</Button>
            </Stack>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: 1.5 }}>
              {PROD_STAGES.map((s) => {
                const st = proj.production[s.key]
                // C-085：audio 完整性状态来自真实 artifact completeness
                // （status 枚举冻结 missing/partial/done）——部分失败如实显示
                const tone = s.key === 'audio' && st.status === 'partial'
                  ? { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', label: '部分完成 ⚠' }
                  : st.done
                    ? (st.stale ? { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', label: '需重做' } : { color: '#16845b', bg: '#eaf8f1', ring: '#cceedd', label: `已完成 v${st.version}` })
                    : { color: '#9aa1b1', bg: '#f3f5f8', ring: '#e3e7ee', label: '未完成' }
                return <Chip key={s.key} size="small" icon={s.icon} label={`${s.label} · ${tone.label}`} sx={{ bgcolor: tone.bg, color: tone.color, border: `1px solid ${tone.ring}`, fontWeight: 700, fontSize: 11, '& .MuiChip-icon': { color: 'inherit' } }} />
              })}
            </Stack>
            {/* C-085：audio 部分失败详情 + 重试入口（Retry = UI action feedback，
                非状态机；重试走既有 produceVideo 链——failed 门控自动重试失败章节） */}
            {proj.production.audio.status === 'partial' && (
              <Stack direction="row" spacing={1.2} alignItems="center" sx={{ mt: 1.2, p: 1.4, borderRadius: 2, bgcolor: '#fff7e8', border: '1px solid #f7dfac' }}>
                <WarningAmberRounded sx={{ color: '#b56b11', fontSize: 18 }} />
                <Typography variant="body2" sx={{ fontSize: 12.5, color: '#7a4d0e', flex: 1 }}>
                  {proj.production.audio.completed_chapters}/{proj.production.audio.expected_chapters} 章节已完成
                  {proj.production.audio.failed_chapters.length > 0 && <> · 失败章节: {proj.production.audio.failed_chapters.join(', ')}</>}
                </Typography>
                <Button size="small" variant="outlined" onClick={produceVideo} disabled={busy !== null}
                  sx={{ borderColor: '#e5c28a', color: '#8a5a10', minWidth: 88 }}>
                  {busy === 'genChain' ? `Retrying ${proj.production.audio.failed_chapters[0] ?? '…'}` : '重试'}
                </Button>
              </Stack>
            )}
            {/* C-081（Phase 1-C）：音频试听——manifest 只读预览，无生成入口（Run Production Chain 是唯一生成入口） */}
            {proj.production.audio.chapters && proj.production.audio.chapters.length > 0 && (
              <Stack spacing={.8} sx={{ mt: 1.2 }}>
                <Typography variant="caption" sx={{ fontSize: 10.5, color: '#8a91a0', fontWeight: 700 }}>音频试听 · 章节（只读预览）</Typography>
                {proj.production.audio.chapters.map((c) => (
                  <Paper key={c.chapter_id} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                    <Typography sx={{ fontSize: 11.5, fontWeight: 700, color: '#3f4659', flexShrink: 0 }}>{c.chapter_id}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ flexShrink: 0 }}>{c.duration.toFixed(1)}s</Typography>
                    <audio controls preload="none" src={`${BACKEND}/api/media/${c.audio_artifact}`} style={{ height: 28, flex: 1, minWidth: 0 }} />
                  </Paper>
                ))}
              </Stack>
            )}
            {(() => {
              const fin = proj.production.final
              const out = fin.content?.output
              const missingFirst = PROD_STAGES.find((s) => !proj.production[s.key].done)
              const ready = fin.done && !fin.stale && !!out
              const fmtDur = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
              return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: ready ? '#cceedd' : fin.done ? '#f7dfac' : '#e9ebf2', bgcolor: ready ? '#f6fcf9' : fin.done ? '#fffaf0' : '#fafbfe' }}>
                <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1.5}>
                  <Stack direction="row" spacing={1.4} alignItems="center" sx={{ minWidth: 0 }}>
                    <Box sx={{ width: 42, height: 42, borderRadius: 2.2, display: 'grid', placeItems: 'center', bgcolor: ready ? '#eaf8f1' : '#f3f5f8', color: ready ? '#16845b' : '#9aa1b1', flexShrink: 0 }}><PlayArrowRounded /></Box>
                    <Box sx={{ minWidth: 0 }}>
                      <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                        <Typography sx={{ fontWeight: 800 }}>Final Output</Typography>
                        {ready ? <StatusChip label="Ready" tone="success" /> : fin.done ? <StatusChip label="stale" tone="warning" /> : <StatusChip label="待生成" tone="neutral" />}
                      </Stack>
                      {ready ? <>
                        <Typography variant="body2" sx={{ mt: .4, fontWeight: 700, fontSize: 13 }}>{out.artifact.split('/').pop()} · {fmtDur(fin.content?.duration ?? 0)} · timeline v{fin.content?.timeline_ref?.version ?? '?'}</Typography>
                        <Typography variant="caption" color="text.secondary">{fin.content?.chapters?.length ?? 0} 章 · 生成于 {fin.updated_at ? new Date(fin.updated_at * 1000).toLocaleString() : '—'}</Typography>
                      </> : fin.done
                        ? <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>上游变化导致失效——重新生成最终视频。</Typography>
                        : <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>{missingFirst && missingFirst.key !== 'final' ? `生产链未完成：先完成「${missingFirst.label}」。` : '下一件需要处理：生成最终视频。'}</Typography>}
                    </Box>
                  </Stack>
                  <Stack direction="row" spacing={1} flexShrink={0}>
                    {ready && out.format === 'mp4' && <Button size="small" variant="outlined" startIcon={<VisibilityRounded />} onClick={() => setPreviewOpen(true)} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Preview</Button>}
                    {ready && <Button size="small" variant="outlined" startIcon={<FolderOpenRounded />} onClick={openFinalFolder} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Open Folder</Button>}
                    <Button size="small" variant="contained" startIcon={busy === 'compose' ? <CircularProgress size={13} color="inherit" /> : <VideoCameraBackRounded />} onClick={composeFinal} disabled={busy !== null || (missingFirst !== undefined && missingFirst.key !== 'final')} sx={{ bgcolor: '#626ed1' }}>{busy === 'compose' ? '合成中…' : ready ? 'Regenerate' : '生成最终视频'}</Button>
                  </Stack>
                </Stack>
              </Paper>
            })()}
          </Paper>

          {/* C-081（Phase 1-C）：字幕预览——只读展示 + Timeline Jump（定位），无编辑入口 */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
              <Box>
                <Typography sx={{ fontWeight: 800 }}>字幕 · Subtitle Preview</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>timeline subtitle track 只读投影——修改走时间事实修正（Correction Flow），此处无编辑。</Typography>
              </Box>
            </Stack>
            <SubtitlePreview timeline={proj.timeline} />
          </Paper>

          {/* 生产状态（原 ⑥b：Final Video + Dependency Chain；AI 按钮收敛到 Assistant——C-076 ②） */}
          <Paper id="ws-final" variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
              <Box>
                <Typography sx={{ fontWeight: 800 }}>生产状态 · Production State</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>Artifact Graph 状态的人类可读投影（state ≠ quality；只读视图——AI 解释走 Assistant）。</Typography>
              </Box>
              <Button size="small" variant="outlined" onClick={fetchProdState} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>刷新</Button>
            </Stack>
            {!prodState
              ? <Typography variant="body2" color="text.secondary">无工作区或投影不可用。</Typography>
              : <>
                  {(() => {
                    const fin = prodState.artifacts.find((a) => a.type === 'final_artifact')
                    const staleChain = prodState.artifacts.filter((a) => a.state === 'stale')
                    const finTone = fin?.state === 'current' ? { color: '#16845b', bg: '#eaf8f1', ring: '#cceedd', label: 'Current' }
                      : fin?.state === 'stale' ? { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', label: 'Stale' }
                      : { color: '#9aa1b1', bg: '#f3f5f8', ring: '#e3e7ee', label: fin?.state === 'missing' ? 'Missing' : 'Unknown' }
                    return <Paper variant="outlined" sx={{ p: 1.8, borderRadius: 3, borderColor: finTone.ring, bgcolor: fin?.state === 'stale' ? '#fffaf0' : fin?.state === 'current' ? '#f6fcf9' : '#fafbfe', mb: 1.5 }}>
                      <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1}>
                        <Box>
                          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                            <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Final Video</Typography>
                            <StatusChip label={finTone.label} tone={fin?.state === 'current' ? 'success' : fin?.state === 'stale' ? 'warning' : 'neutral'} />
                            {fin?.version && <Typography variant="caption" color="text.secondary">{fin.version}</Typography>}
                          </Stack>
                          {fin?.state === 'stale' && fin.stale_reason
                            ? <Typography variant="body2" color="text.secondary" sx={{ mt: .4, fontSize: 12.5 }}>
                                Reason: {fin.stale_reason.source} changed（{fin.stale_reason.source_version} → 当前）　·　Needs: {staleChain.filter((a) => a.type !== 'final_artifact').map((a) => a.type).join(' · ') || 'render execution · composition'}
                              </Typography>
                            : <Typography variant="body2" color="text.secondary" sx={{ mt: .4, fontSize: 12.5 }}>{fin?.state === 'current' ? '基于最新事实——无需重新生成。' : fin?.state === 'missing' ? '尚未生成最终视频。' : '状态无法确定。'}</Typography>}
                        </Box>
                      </Stack>
                    </Paper>
                  })()}
                  <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .8 }}>Dependency Chain</Typography>
                  <Stack spacing={.6}>
                    {prodState.artifacts.map((a) => {
                      const icon = a.state === 'current' ? <CheckRounded sx={{ fontSize: 14, color: '#16845b' }} />
                        : a.state === 'stale' ? <WarningAmberRounded sx={{ fontSize: 14, color: '#b56b11' }} />
                        : <HelpOutlineRounded sx={{ fontSize: 14, color: '#9aa1b1' }} />
                      return <Paper key={a.type} variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: a.state === 'stale' ? '#f7dfac' : '#e9ebf2', bgcolor: a.state === 'stale' ? '#fffaf0' : '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                        <Box sx={{ display: 'grid', placeItems: 'center', width: 22 }}>{icon}</Box>
                        <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', width: 170 }}>{a.ref}</Typography>
                        <Typography variant="caption" color="text.secondary" sx={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {a.state === 'current' ? 'current' : a.state === 'stale' ? `stale — ${a.stale_reason?.source} ${a.stale_reason?.source_version} changed` : a.state}
                        </Typography>
                        {a.version && <Typography variant="caption" color="text.secondary" sx={{ width: 48, textAlign: 'right' }}>{a.version}</Typography>}
                      </Paper>
                    })}
                  </Stack>
                </>}
          </Paper>

          {/* Quality 概要（C-076：raw 列表进系统内部；此处只留计数） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
              <Box>
                <Typography sx={{ fontWeight: 800 }}>Quality</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>观察层不修改 Artifact（M6）——信号详情在「系统内部」。</Typography>
              </Box>
              <Button size="small" variant="outlined" startIcon={busy === 'quality' ? <CircularProgress size={12} color="inherit" /> : <WarningAmberRounded />} onClick={collectQuality} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'quality' ? '采集中…' : '采集'}</Button>
            </Stack>
            {proj.quality.exists && proj.quality.report
              ? <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
                  <Chip size="small" label={`Report ${proj.quality.report.report_id} · snapshot`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
                  {proj.quality.report.summary.error > 0 && <Chip size="small" label={`Errors ${proj.quality.report.summary.error}`} sx={{ bgcolor: '#fdecec', color: '#c05656', fontWeight: 700, fontSize: 10.5 }} />}
                  {proj.quality.report.summary.warning > 0 && <Chip size="small" label={`Warnings ${proj.quality.report.summary.warning}`} sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10.5 }} />}
                  <Button size="small" variant="text" onClick={() => setDevOpen(true)} sx={{ color: '#626ed1', fontSize: 11.5 }}>查看信号详情 →</Button>
                </Stack>
              : <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>未采集——点击「采集」运行确定性规则（5 个 Signal Provider），不改变任何 Artifact。</Typography>}
          </Paper>

          {/* 时间事实修正（原 ⑦ 精简：Correction Review——人工入口非 AI 入口） */}
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
              <Box>
                <Typography sx={{ fontWeight: 800 }}>时间事实修正 · Corrections</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>Timeline Patch 人工生成入口（非编辑器）——未确认内容不成为系统事实；修正后 render/final 单跳失效（C-036）。</Typography>
              </Box>
              <Button size="small" variant="outlined" startIcon={<AddRounded />} onClick={() => { setCorrType('subtitle_shift'); setCorrTarget(''); setCorrDelta(0); setCorrPreview(null); setCorrOpen(true) }} disabled={busy !== null || !proj.production.timeline.done} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>+ New Correction</Button>
            </Stack>
            {proj.corrections.pending.length === 0 && proj.corrections.applied.length === 0
              ? <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>无修正记录——timeline 生成后可创建（字幕偏移 / 场景时长调整 / 边界对齐）。</Typography>
              : <Stack spacing={.8}>
                  {proj.corrections.pending.map((c) => {
                    const t = CORR_TYPES.find((x) => x.key === c.patch_type)
                    return <Paper key={c.proposal_id} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fbfcff' }}>
                      <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" sx={{ mb: .4 }}>
                        <Chip size="small" label={t?.label ?? c.patch_type} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10 }} />
                        <Chip size="small" label="待确认" sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10 }} />
                      </Stack>
                      <Typography variant="body2" sx={{ fontWeight: 700, fontSize: 12.5 }}>{c.target.item_ref}</Typography>
                      <Typography variant="caption" color="text.secondary">{fmtTime(c.before.start)} - {fmtTime(c.before.end)}　→　{c.delta_sec > 0 ? '+' : ''}{c.delta_sec}s　→　{fmtTime(c.after.start)} - {fmtTime(c.after.end)}</Typography>
                      <Stack direction="row" spacing={1} sx={{ mt: .8 }}>
                        <Button size="small" variant="contained" startIcon={busy === 'corrDecide' ? <CircularProgress size={12} color="inherit" /> : <CheckRounded />} onClick={() => decideCorrection(c.proposal_id, true)} disabled={busy !== null} sx={{ bgcolor: '#16845b', fontSize: 11.5 }}>Confirm</Button>
                        <Button size="small" variant="outlined" color="error" onClick={() => decideCorrection(c.proposal_id, false)} disabled={busy !== null} sx={{ borderColor: '#f2d8d8', color: '#c05656', fontSize: 11.5 }}>Reject</Button>
                      </Stack>
                    </Paper>
                  })}
                  {proj.corrections.applied.length > 0 && <Typography variant="caption" color="text.secondary">已应用 {proj.corrections.applied.length} 个补丁（timeline 消费链）——回滚 = 反向 patch（CLI）。</Typography>}
                </Stack>}
          </Paper>
        </Box>

        {/* ═══ Assistant 常驻栏（C-076 ②：唯一 AI 入口）═══ */}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
          <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
            <Typography sx={{ fontWeight: 800 }}>Production Assistant</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3, mb: 1.2 }}>唯一 AI 入口——AI 只推动治理链，不替代治理链（M8-03）。</Typography>
            {/* 三动作（Why? / What changes? / Proceed?——C-076 冻结） */}
            <Stack direction="column" spacing={.8}>
              <Button size="small" fullWidth variant="outlined" startIcon={busy === 'explain' ? <CircularProgress size={12} color="inherit" /> : <PsychologyRounded />} onClick={() => runExplanation('final_artifact')} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'explain' ? '解释中…' : 'Why? · 查看原因'}</Button>
              <Button size="small" fullWidth variant="outlined" startIcon={busy === 'impact' ? <CircularProgress size={12} color="inherit" /> : <AutoAwesomeRounded />} onClick={runImpact} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'impact' ? '分析中…' : 'What changes? · 查看影响'}</Button>
              <Button size="small" fullWidth variant="outlined" startIcon={busy === 'plan' ? <CircularProgress size={12} color="inherit" /> : <LayersRounded />} onClick={runPlan} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'plan' ? '规划中…' : 'Proceed? · 进入审批'}</Button>
            </Stack>
            <Divider sx={{ my: 1.4 }} />
            <Stack spacing={1} sx={{ maxHeight: 320, overflowY: 'auto', mb: 1.2 }}>
              {chat.length === 0 && <Typography variant="body2" color="text.secondary">询问生产状态（"当前什么状态？"）或解释（"为什么最终视频需要重新生成？"）——动作请求（"重新生成"）只进入治理链。</Typography>}
              {chat.map((m, i) => (
                <Paper key={i} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: m.role === 'user' ? '#dfe3ff' : '#e9ebf2', bgcolor: m.role === 'user' ? '#f4f5ff' : '#fbfcff', alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%' }}>
                  <Stack direction="row" spacing={.8} alignItems="center" sx={{ mb: .4 }}>
                    <Chip size="small" label={m.role === 'user' ? 'User' : `Assistant${m.resp ? ` · ${m.resp.type}` : ''}`} sx={{ bgcolor: m.role === 'user' ? '#eef0ff' : '#f3f5f8', color: m.role === 'user' ? '#5264c8' : '#6b7280', fontWeight: 700, fontSize: 10 }} />
                  </Stack>
                  <Typography variant="body2" sx={{ fontSize: 12.5, whiteSpace: 'pre-wrap', color: '#3f4659' }}>{m.content}</Typography>
                  {m.resp?.related_refs && m.resp.related_refs.length > 0 && <Stack direction="row" spacing={.6} flexWrap="wrap" useFlexGap sx={{ mt: .8 }}>
                    {m.resp.related_refs.map((r, j) => <Chip key={j} size="small" label={`${r.source} · ${r.ref}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 9.5 }} />)}
                  </Stack>}
                  {m.resp?.type === 'action_request' && (
                    <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                      {/* C-066 F5：Action 只进治理 UI（[Open Regeneration Approval] → M7-04）；无执行按钮 */}
                      <Button size="small" variant="contained" startIcon={busy === 'plan' ? <CircularProgress size={12} color="inherit" /> : <CheckRounded />} onClick={runPlan} disabled={busy !== null} sx={{ bgcolor: '#626ed1', fontSize: 11.5 }}>Open Regeneration Approval</Button>
                    </Stack>
                  )}
                  {m.resp?.type === 'modification_request' && (
                    <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                      {/* C-083：修改意图只进修改闭环（[Open Modification Proposal] → Change Proposal → Approval）；无直接修改 */}
                      <Button size="small" variant="contained" startIcon={busy === 'modPropose' ? <CircularProgress size={12} color="inherit" /> : <EditNoteRounded />} onClick={openModification} disabled={busy !== null} sx={{ bgcolor: '#626ed1', fontSize: 11.5 }}>Open Modification Proposal</Button>
                    </Stack>
                  )}
                  {m.resp?.type === 'explanation' && (
                    <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                      <Button size="small" variant="outlined" onClick={runImpact} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5 }}>View Impact</Button>
                      <Button size="small" variant="outlined" onClick={runPlan} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5 }}>View Plan</Button>
                    </Stack>
                  )}
                </Paper>
              ))}
              {busy === 'chat' && <Typography variant="caption" color="text.secondary">思考中…</Typography>}
            </Stack>
            <Stack direction="row" spacing={1}>
              <TextField size="small" fullWidth value={chatInput} onChange={(e) => setChatInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') sendMessage() }} placeholder="询问生产状态 / 为什么需要重新生成？ / 重新生成…" sx={{ '& .MuiOutlinedInput-root': { borderRadius: 2.5 } }} />
              <Button variant="contained" startIcon={busy === 'chat' ? <CircularProgress size={13} color="inherit" /> : <SendRounded />} onClick={sendMessage} disabled={busy !== null || !chatInput.trim()} sx={{ bgcolor: '#626ed1' }}>发送</Button>
            </Stack>
          </Paper>
        </Box>
      </Box>

      {/* ═══ 系统内部 · Developer View（C-076：隐藏证明层，非删除——技术用户看到治理架构）═══ */}
      <Drawer anchor="right" open={devOpen} onClose={() => setDevOpen(false)} PaperProps={{ sx: { width: { xs: '100%', sm: 480 }, p: 2.2 } }}>
        <Typography sx={{ fontWeight: 900, fontSize: 15 }}>系统内部 · System Inspector</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>治理架构证明层（git object database 类比）——普通用户不需要；技术用户在这里看到 Artifact 版本 / 质量信号 / 决策日志。</Typography>

        {/* Agent Context（原 ⑥c：Agent 的"眼睛"） */}
        <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', mb: 2 }}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
            <Box>
              <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Agent Context Inspector</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>M8-01 治理世界视图（Projection 非 Memory）——只引用版本不复制事实。</Typography>
            </Box>
            <Button size="small" variant="outlined" startIcon={busy === 'ctx' ? <CircularProgress size={13} color="inherit" /> : <AutoAwesomeRounded />} onClick={buildAgentCtx} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'ctx' ? '构建中…' : 'Build Context'}</Button>
          </Stack>
          {!agentCtx
            ? <Typography variant="body2" color="text.secondary">未构建——点击「Build Context」生成确定性只读上下文（无 LLM；runtime/agent_context.json 为 Derived Cache）。</Typography>
            : <>
                <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" sx={{ mb: 1.2 }}>
                  <Chip size="small" label={`context v${agentCtx.context_version}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
                  <Chip size="small" label={`workspace: ${agentCtx.project.workspace_id}`} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10.5 }} />
                  <Chip size="small" label={`production_state: ${agentCtx.production_state.artifact} ${agentCtx.production_state.version}`} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10.5 }} />
                </Stack>
                <Stack spacing={.6}>
                  {[
                    { label: 'Quality Signals', items: agentCtx.quality.signals_ref },
                    { label: 'Impact Reports', items: agentCtx.impact.reports_ref },
                    { label: 'Regeneration Plans', items: agentCtx.regeneration.plans_ref },
                  ].map((g) => (
                    <Paper key={g.label} variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                      <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#8a91a0', width: 150 }}>{g.label}</Typography>
                      <Typography variant="caption" color="text.secondary" sx={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{g.items.length === 0 ? '（无）' : g.items.join(' · ')}</Typography>
                      <Chip size="small" label={`${g.items.length}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10 }} />
                    </Paper>
                  ))}
                  <Paper variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                    <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#8a91a0', width: 150 }}>Capabilities</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>{agentCtx.capabilities.related.join(' · ')}</Typography>
                    <Chip size="small" label="related" sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10 }} />
                  </Paper>
                  <Paper variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                    <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#8a91a0', width: 150 }}>Decision Log</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>{agentCtx.decision_log_ref.latest || '（无）'} · 只读（C-062 ⑤）</Typography>
                  </Paper>
                </Stack>
              </>}
        </Paper>

        {/* 质量信号 raw（原 ⑧ 列表：Signals + Assisted Suggestions） */}
        <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.2 }}>
            <Box>
              <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>质量信号 · Quality Signals</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>Signal 产生事实，Report 展示事实，Correction 改变事实——观察层不修改 Artifact（M6）。</Typography>
            </Box>
            <Button size="small" variant="outlined" startIcon={busy === 'candGen' ? <CircularProgress size={12} color="inherit" /> : <AutoAwesomeRounded />} onClick={genCandidates} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 12 }}>{busy === 'candGen' ? '生成中…' : '生成候选'}</Button>
          </Stack>
          {!proj.quality.exists
            ? <Typography variant="body2" color="text.secondary">未采集——在主视图「Quality」点「采集」运行确定性规则。</Typography>
            : <>
                {proj.quality.proposals.length > 0 && <>
                  <Divider sx={{ my: 1.2 }} />
                  <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .8 }}>Assisted Suggestions <Box component="span" sx={{ fontWeight: 400, fontSize: 11, color: '#8a91a0' }}>候选修正提案（rule_based_v0，无 LLM）</Box></Typography>
                  <Stack spacing={.8}>
                    {proj.quality.proposals.map((p) => (
                      <Paper key={p.proposal_id} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fbfcff' }}>
                        <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1}>
                          <Box sx={{ minWidth: 0 }}>
                            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                              <Chip size="small" label={p.proposal_type} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
                              <Chip size="small" label={proposalStatusLabel[p.status] ?? p.status} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10.5 }} />
                              <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10.5 }}>{p.proposal_id} ← {p.source_signal}</Typography>
                            </Stack>
                            <Typography variant="body2" sx={{ mt: .5, fontWeight: 700, fontSize: 13 }}>{proposalDesc(p)}</Typography>
                            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .2 }}>Target: {p.target.artifact_ref}</Typography>
                          </Box>
                          {p.status === 'generated' && <Stack direction="row" spacing={1} flexShrink={0}>
                            <Button size="small" variant="contained" onClick={() => reviewProposal(p)} disabled={busy !== null} sx={{ bgcolor: '#626ed1', fontSize: 12 }}>Review</Button>
                            <Button size="small" variant="outlined" onClick={() => decideProposal(p.proposal_id, false)} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#8a91a0', fontSize: 12 }}>Dismiss</Button>
                          </Stack>}
                        </Stack>
                      </Paper>
                    ))}
                  </Stack>
                </>}
                {proj.quality.signals.length === 0
                  ? <Typography variant="body2" color="text.secondary">无异常信号。</Typography>
                  : <Stack spacing={.8}>
                      {proj.quality.signals.map((s) => (
                        <Paper key={s.signal_id} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fbfcff' }}>
                          <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1}>
                            <Box sx={{ minWidth: 0 }}>
                              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                                <Chip size="small" label={s.signal_type} sx={{ bgcolor: s.severity === 'error' ? '#fdecec' : '#fff7e8', color: s.severity === 'error' ? '#c05656' : '#b56b11', fontWeight: 700, fontSize: 10.5 }} />
                                <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10.5 }}>{s.signal_id}</Typography>
                              </Stack>
                              <Typography variant="body2" sx={{ mt: .5, fontWeight: 700, fontSize: 13 }}>{s.target.ref}</Typography>
                              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .2 }}>Source: {s.source_artifact.type} v{s.source_artifact.version}</Typography>
                            </Box>
                            <Stack direction="row" spacing={1} flexShrink={0}>
                              <Button size="small" variant="text" onClick={() => setQcContext(s)} sx={{ color: '#626ed1', fontSize: 12 }}>Open Context</Button>
                              {/* C-054 ⑥：Open Correction 只打开 M5 Review（不创建 Patch——中间必须经过人工判断） */}
                              <Button size="small" variant="outlined" onClick={() => { setCorrType('subtitle_shift'); setCorrTarget(''); setCorrDelta(0); setCorrPreview(null); setCorrOpen(true) }} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 12 }}>Open Correction</Button>
                            </Stack>
                          </Stack>
                        </Paper>
                      ))}
                    </Stack>}
              </>}
        </Paper>
      </Drawer>
    </>}

    {/* 创建对话框 */}
    <Dialog open={createOpen} onClose={() => { if (busy !== 'create') setCreateOpen(false) }} fullWidth maxWidth="sm">
      <DialogTitle>创建剧本工作区<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>Creative Intent → Script Pipeline（A-011）</Box></DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>选择创作方向预设——选择即生成约束（不是调 prompt）。</Typography>
        {/* C-076 Phase 6：GitHub Repo URL 导入（拉取 README 作为源素材；30 秒内 Project Understanding） */}
        <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700 }}>输入 GitHub 仓库 URL</Typography>
        <TextField size="small" fullWidth value={repoUrl} onChange={(e) => { setRepoUrl(e.target.value); if (e.target.value) setSourceFile(null) }} placeholder="https://github.com/owner/repo" sx={{ my: 1, '& .MuiOutlinedInput-root': { borderRadius: 2.5 } }} />
        <Divider sx={{ my: .5 }}><Typography variant="caption" color="text.secondary">或上传素材文件</Typography></Divider>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mt: 1.5 }}>
          <Button variant="outlined" startIcon={<AddPhotoAlternateRounded />} onClick={() => fileRef.current?.click()} disabled={busy === 'create'} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>选择文件</Button>
          {sourceFile && <Typography variant="caption" color="text.secondary">{sourceFile.name}</Typography>}
          {sourceFile && <IconButton size="small" onClick={() => setSourceFile(null)}><CloseRounded fontSize="small" /></IconButton>}
        </Stack>
        <Stack direction="row" spacing={1} alignItems="center" sx={{ flexWrap: 'wrap', gap: 1, mt: 1.5 }}>
          <Typography variant="caption" color="text.secondary">预设：</Typography>
          {presets.map((p) => <Chip key={p.preset_id} label={p.display.name} onClick={() => setCreatePreset(p.preset_id)} color={createPreset === p.preset_id ? 'primary' : 'default'} sx={{ fontWeight: 700 }} />)}
          {presets.length === 0 && <Typography variant="caption" color="text.secondary">（加载中…）</Typography>}
        </Stack>
        {/* C-086-B：Import Job 阶段可观察性——阶段来自真实执行状态（后端
            派生），前端不模拟进度；已耗时前端本地计时（提交时刻起） */}
        {busy === 'create' && (
          <Paper variant="outlined" sx={{ mt: 2, p: 1.6, borderRadius: 2.5, borderColor: '#dfe2f2', bgcolor: '#fafbff' }}>
            <Stack spacing={.6}>
              <Typography variant="body2" sx={{ fontWeight: 700, color: '#4e5ac3' }}>正在分析，耗时取决于内容规模和模型响应。</Typography>
              {job && job.stage_total > 0 && (
                <Typography variant="caption" color="text.secondary">
                  阶段 {job.stage_index}/{job.stage_total} · {job.stage_label} · 已运行 {fmtJobElapsed(jobStartAt)}
                </Typography>
              )}
            </Stack>
          </Paper>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => { setCreateOpen(false); setSourceFile(null); setRepoUrl(''); setCreatePreset('') }} disabled={busy !== null}>取消</Button>
        <Button variant="contained" startIcon={busy === 'create' ? <CircularProgress size={14} color="inherit" /> : <PlayArrowRounded />} onClick={createWs} disabled={busy !== null || (!sourceFile && !repoUrl.trim())} sx={{ bgcolor: '#626ed1' }}>{busy === 'create' ? '生成中…' : '创建并生成'}</Button>
      </DialogActions>
    </Dialog>
    <input ref={fileRef} type="file" style={{ display: 'none' }} onChange={(event) => { setSourceFile(event.target.files?.[0] ?? null); event.target.value = '' }} />

    {/* 换预设对话框：选卡 → Intent Diff → Apply */}
    <Dialog open={changeOpen} onClose={() => { if (busy !== 'preset') setChangeOpen(false) }} fullWidth maxWidth="md">
      <DialogTitle>更换创作方向<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>选择 → 预览意图差异 → Apply（重新生成脚本候选）</Box></DialogTitle>
      <DialogContent>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 1.2 }}>
          {presets.filter((p) => p.preset_id !== proj?.preset?.preset_id).map((p) => <Paper key={p.preset_id} variant="outlined" onClick={() => setCandidate(p)} sx={{ p: 1.6, borderRadius: 2.5, cursor: 'pointer', borderColor: candidate?.preset_id === p.preset_id ? '#8c96ed' : '#e5e8f0', bgcolor: candidate?.preset_id === p.preset_id ? '#f4f5ff' : '#fff', '&:hover': { borderColor: '#8c96ed' } }}>
            <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>{p.display.name}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>{plabel('tone', p.narrative_direction.tone)} · {plabel('pacing', p.narrative_direction.pacing)} · {plabel('hook_strategy', p.narrative_direction.hook_strategy)}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{plabel('color_system', p.visual_direction.color_system)} · {plabel('layout', p.visual_direction.layout)} · {plabel('illustration_style', p.visual_direction.illustration_style)}</Typography>
          </Paper>)}
        </Box>
        {candidate && <>
          <Divider sx={{ my: 2 }} />
          <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Intent Change：{proj?.preset?.display.name} → {candidate.display.name}</Typography>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>应用后将重新生成脚本候选（Plan Axes 重跑，源不变）。</Typography>
          {diffRows.length === 0 ? <Typography variant="body2" color="text.secondary">无字段差异。</Typography>
            : <Stack spacing={.6}>{diffRows.map((r, i) => <Stack key={i} direction="row" spacing={1.2} alignItems="center"><Chip size="small" label={r.label} sx={{ width: 44, bgcolor: '#f3f5f8', fontSize: 10.5, fontWeight: 700 }} /><Typography variant="caption" sx={{ width: 110, color: '#8a91a0', fontWeight: 700 }}>{r.field}</Typography><Typography variant="caption" sx={{ textDecoration: 'line-through', color: '#b56b11' }}>{r.from}</Typography><ChevronRightRounded sx={{ fontSize: 15, color: '#9aa1b1' }} /><Typography variant="caption" sx={{ color: '#16845b', fontWeight: 800 }}>{r.to}</Typography></Stack>)}</Stack>}
        </>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => { setChangeOpen(false); setCandidate(null) }} disabled={busy !== null}>取消</Button>
        <Button variant="contained" startIcon={busy === 'preset' ? <CircularProgress size={14} color="inherit" /> : <CheckRounded />} onClick={() => candidate && applyPreset(candidate.preset_id, candidate.display.name)} disabled={busy !== null || !candidate} sx={{ bgcolor: '#626ed1' }}>{busy === 'preset' ? '重跑中（LLM 约 10~30 秒）…' : 'Apply 并重新生成'}</Button>
      </DialogActions>
    </Dialog>

    {/* Scene Proposal 入口（C-031 交接） */}
    <Dialog open={handoffOpen} onClose={() => setHandoffOpen(false)} fullWidth maxWidth="sm">
      <DialogTitle>Scene Proposal 入口<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>C-031 · 创建决策 · 人工确认</Box></DialogTitle>
      <DialogContent>
        <Alert icon={<InfoRounded fontSize="small" />} severity="info" sx={{ borderRadius: 2.5, mb: 1.5 }}>scene_plan.json 已就绪（{proj?.scene_plan?.chapters?.length ?? 0} 章）。Scene Proposal 决策链由 M3 治理体系承接（AI 产候选 → 人工确认 → Artifact Version）；A-012 完成交接入口，桥接（scene_plan → M1 Scene Proposal 链路）待接线。</Alert>
        <Typography variant="body2" color="text.secondary">后续步骤：逐场景生成候选 → 确认 → scene 资产版本（C-036 Rule 4：仅确认的 Artifact Version 创建跨阶段依赖）。</Typography>
      </DialogContent>
      <DialogActions><Button onClick={() => { setHandoffOpen(false) }}>关闭</Button></DialogActions>
    </Dialog>

    {/* Quality Signal Context（M6-02，C-054 ④：Open Context 只查看证据，不产生事实） */}
    <Dialog open={qcContext !== null} onClose={() => setQcContext(null)} fullWidth maxWidth="sm">
      <DialogTitle>质量信号详情<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>quality/signals/{qcContext?.signal_id ?? ''}.json · 只读</Box></DialogTitle>
      <DialogContent>
        {qcContext && <Stack spacing={1.2}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Chip size="small" label={qcContext.signal_type} sx={{ bgcolor: qcContext.severity === 'error' ? '#fdecec' : '#fff7e8', color: qcContext.severity === 'error' ? '#c05656' : '#b56b11', fontWeight: 700, fontSize: 10.5 }} />
            <Chip size="small" label={qcContext.severity} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10.5 }} />
          </Stack>
          <Typography variant="body2" sx={{ fontWeight: 700, fontSize: 13 }}>Target: {qcContext.target.artifact_type} · {qcContext.target.ref}</Typography>
          <Typography variant="caption" color="text.secondary">Source: {qcContext.source_artifact.type} v{qcContext.source_artifact.version}　Generated From: {qcContext.generated_from.map((g) => `${g.type} v${g.version}`).join(' · ') || '—'}</Typography>
          <Divider />
          <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700 }}>Evidence（证明材料，非评价）</Typography>
          <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 2.5, bgcolor: '#fbfcff', borderColor: '#e5e8f0' }}>
            <Typography variant="body2" component="pre" sx={{ fontSize: 12, whiteSpace: 'pre-wrap', wordBreak: 'break-all', m: 0, color: '#3d4356' }}>{JSON.stringify(qcContext.evidence, null, 2)}</Typography>
          </Paper>
        </Stack>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setQcContext(null)}>关闭</Button>
        <Button variant="contained" onClick={() => { setCorrType('subtitle_shift'); setCorrTarget(''); setCorrDelta(0); setCorrPreview(null); setCorrOpen(true); setQcContext(null) }} sx={{ bgcolor: '#626ed1' }}>Open Correction（M5 Review）</Button>
      </DialogActions>
    </Dialog>

    {/* M7-02（C-058 ⑥）：Impact Analysis 对话框——解释性视图（无 Regenerate/Fix/Apply） */}
    <Dialog open={impactReport !== null} onClose={() => setImpactReport(null)} fullWidth maxWidth="sm">
      <DialogTitle>Impact Analysis<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>影响范围解释性投影 · 不决定生产动作</Box></DialogTitle>
      <DialogContent>
        {impactReport && <Stack spacing={1.4}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Chip size="small" label={`Changed: ${impactReport.source.artifact} ${impactReport.source.version}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
            <Typography variant="caption" color="text.secondary">{impactReport.report_id} · snapshot</Typography>
          </Stack>
          <Box>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Affected</Typography>
            <Stack spacing={.5}>
              {impactReport.affected.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>无下游依赖。</Typography>}
              {impactReport.affected.map((a) => (
                <Paper key={`${a.artifact}-${a.impact}`} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: a.impact === 'direct' ? '#f7dfac' : '#e9ebf2', bgcolor: a.impact === 'direct' ? '#fffaf0' : '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <WarningAmberRounded sx={{ fontSize: 14, color: '#b56b11' }} />
                  <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', flex: 1 }}>{a.artifact} {a.version}</Typography>
                  <Chip size="small" label={a.impact === 'direct' ? 'direct dependency' : 'transitive'} sx={{ bgcolor: a.impact === 'direct' ? '#fff0d9' : '#f3f5f8', color: a.impact === 'direct' ? '#8a5a10' : '#6b7280', fontWeight: 700, fontSize: 10 }} />
                </Paper>
              ))}
            </Stack>
          </Box>
          <Box>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Unaffected</Typography>
            <Stack direction="row" spacing={.6} flexWrap="wrap" useFlexGap>
              {impactReport.unaffected.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>无。</Typography>}
              {impactReport.unaffected.map((a) => <Chip key={a.artifact} size="small" label={`${a.artifact} ${a.version}`} sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10.5 }} />)}
            </Stack>
          </Box>
          <Divider />
          <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700 }}>Report（快照 · runtime/impact_reports/）</Typography>
          <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 2.5, bgcolor: '#fbfcff', borderColor: '#e5e8f0' }}>
            <Typography variant="body2" component="pre" sx={{ fontSize: 11.5, whiteSpace: 'pre-wrap', wordBreak: 'break-all', m: 0, color: '#3d4356' }}>{JSON.stringify(impactReport, null, 2)}</Typography>
          </Paper>
        </Stack>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setImpactReport(null)}>关闭</Button>
        <Button variant="contained" onClick={() => setImpactReport(null)} sx={{ bgcolor: '#626ed1' }}>Export Report</Button>
      </DialogActions>
    </Dialog>

    {/* M7-03（C-059 ①）：Regeneration Plan 对话框——生产恢复建议图（无 Run Now/Execute/Fix） */}
    <Dialog open={planReport !== null} onClose={() => setPlanReport(null)} fullWidth maxWidth="sm">
      <DialogTitle>Regeneration Plan<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>生产恢复建议图 · 不执行/不批准/不修改（C-059）</Box></DialogTitle>
      <DialogContent>
        {planReport && <Stack spacing={1.4}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Chip size="small" label={`Reason: ${planReport.source.artifact} ${planReport.source.version} changed`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
            <Typography variant="caption" color="text.secondary">{planReport.plan_id} · {planReport.status} · {planReport.impact_report_ref}</Typography>
          </Stack>
          <Box>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Steps</Typography>
            <Stack spacing={.6}>
              {planReport.steps.map((s) => (
                <Paper key={s.order} variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#8a91a0', width: 22 }}>{s.order}</Typography>
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659' }}>{s.action} → {s.target}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{s.reason}</Typography>
                  </Box>
                </Paper>
              ))}
            </Stack>
          </Box>
          <Divider />
          <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700 }}>Plan（快照 · runtime/regeneration_plans/）</Typography>
          <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 2.5, bgcolor: '#fbfcff', borderColor: '#e5e8f0' }}>
            <Typography variant="body2" component="pre" sx={{ fontSize: 11.5, whiteSpace: 'pre-wrap', wordBreak: 'break-all', m: 0, color: '#3d4356' }}>{JSON.stringify(planReport, null, 2)}</Typography>
          </Paper>
        </Stack>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setPlanReport(null)}>关闭</Button>
        {/* C-060 ③⑦：Approval 只授权不执行（无 Run Now/Execute/Fix/Apply Repair）；批准后走既有 run_* 链 */}
        <Button variant="outlined" startIcon={busy === 'reject' ? <CircularProgress size={13} color="inherit" /> : <CloseRounded />} onClick={() => decidePlan(planReport?.plan_id ?? '', false)} disabled={busy !== null} sx={{ borderColor: '#f2d8d8', color: '#c05656' }}>Reject</Button>
        <Button variant="contained" startIcon={busy === 'approve' ? <CircularProgress size={13} color="inherit" /> : <CheckRounded />} onClick={() => decidePlan(planReport?.plan_id ?? '', true)} disabled={busy !== null} sx={{ bgcolor: '#626ed1' }}>{busy === 'approve' ? '批准中…' : 'Approve Execution'}</Button>
      </DialogActions>
    </Dialog>

    {/* M8-02（C-064）：Explanation Panel——生产事实解释（Why，非行动；无 Fix/Execute/Apply） */}
    <Dialog open={explanation !== null} onClose={() => setExplanation(null)} fullWidth maxWidth="sm">
      <DialogTitle>Production Explanation<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>生产事实解释 · 只解释"为什么"（Explanation ≠ Action / Recommendation）</Box></DialogTitle>
      <DialogContent>
        {explanation && <Stack spacing={1.4}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Chip size="small" label={`Subject: ${explanation.subject.artifact} ${explanation.subject.version}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
            <Typography variant="caption" color="text.secondary">explanation v{explanation.explanation_version} · 确定性模板（无 LLM）</Typography>
          </Stack>
          <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#f7dfac', bgcolor: '#fffaf0' }}>
            <Typography variant="body2" sx={{ fontSize: 13, color: '#5c5240', lineHeight: 1.7 }}>{explanation.narrative}</Typography>
          </Paper>
          <Box>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Why?（cause）</Typography>
            <Stack spacing={.5}>
              {explanation.cause.map((c, i) => (
                <Paper key={i} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <WarningAmberRounded sx={{ fontSize: 14, color: '#b56b11' }} />
                  <Typography sx={{ fontSize: 12.5, color: '#3f4659' }}>{c}</Typography>
                </Paper>
              ))}
            </Stack>
          </Box>
          <Box>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Evidence（句子级追溯，F2）</Typography>
            <Stack spacing={.5}>
              {explanation.evidence.map((ev, i) => (
                <Paper key={i} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}>
                  <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                    <Chip size="small" label={ev.source} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10 }} />
                    <Typography variant="caption" sx={{ fontSize: 11.5, fontWeight: 700, color: '#5264c8' }}>{ev.ref}</Typography>
                  </Stack>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{ev.detail}</Typography>
                </Paper>
              ))}
            </Stack>
          </Box>
        </Stack>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setExplanation(null)}>关闭</Button>
        {/* C-064 ②③：只有查看类动作（View Evidence = 本面板；View Impact/Plan 跳转）；无 Fix/Execute/Apply */}
        <Button variant="outlined" onClick={() => { setExplanation(null); runImpact() }} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>View Impact</Button>
        <Button variant="outlined" onClick={() => { setExplanation(null); runPlan() }} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>View Plan</Button>
      </DialogActions>
    </Dialog>

    {/* Final Output 预览（C-047 ⑤：/api/media 服务 renders/final 产物） */}
    <Dialog open={previewOpen} onClose={() => setPreviewOpen(false)} fullWidth maxWidth="md">
      <DialogTitle>最终视频预览<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>renders/final 产物 · 只读</Box></DialogTitle>
      <DialogContent>
        {proj?.production?.final?.content?.output?.format === 'mp4'
          ? <video controls autoPlay src={`${BACKEND}/api/media/${proj.production.final.content.output.artifact}`} style={{ width: '100%', borderRadius: 10, bgcolor: '#000', maxHeight: '60vh' }} />
          : <Alert icon={<InfoRounded fontSize="small" />} severity="info" sx={{ borderRadius: 2.5 }}>mock 产物不可预览——真实 mp4 由 ffmpeg provider 生成（CLI：script render-execute --provider ffmpeg && script compose --provider ffmpeg_concat）。</Alert>}
      </DialogContent>
      <DialogActions><Button onClick={() => setPreviewOpen(false)}>关闭</Button></DialogActions>
    </Dialog>

    {/* Correction 创建对话框（M5-04：Correction Session = 前端 draft，未确认不落盘） */}
    <Dialog open={corrOpen} onClose={() => setCorrOpen(false)} fullWidth maxWidth="sm">
      <DialogTitle>新建时间事实修正<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>Timeline Patch 人工生成入口 · 非编辑器</Box></DialogTitle>
      <DialogContent>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.5 }}>输入修改意图（human intent）——Suggested 不存在于 v0.1；Before 读 timeline 事实，After 由操作计算，不修改任何 Artifact。</Typography>
        <Stack spacing={1.5}>
          <Stack direction="row" spacing={1} alignItems="center">
            <Typography variant="caption" sx={{ width: 64, fontWeight: 700, color: '#8a91a0', flexShrink: 0 }}>类型</Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              {CORR_TYPES.map((t) => <Chip key={t.key} label={t.label} onClick={() => { setCorrType(t.key); setCorrTarget(''); setCorrPreview(null) }} color={corrType === t.key ? 'primary' : 'default'} sx={{ fontWeight: 700 }} />)}
            </Stack>
          </Stack>
          <Stack direction="row" spacing={1} alignItems="flex-start">
            <Typography variant="caption" sx={{ width: 64, fontWeight: 700, color: '#8a91a0', flexShrink: 0, mt: 1 }}>目标</Typography>
            <Box sx={{ flex: 1 }}>
              {/* 原生 select（MUI v9 无 native Select——目标选择是表单语义，非自定义组件） */}
              <select
                value={corrTarget}
                onChange={(e) => { setCorrTarget(e.target.value); setCorrPreview(null) }}
                style={{ width: '100%', padding: '8px 10px', borderRadius: 8, border: '1px solid #dfe2f2', background: '#fff', fontSize: 13, fontFamily: 'inherit', color: '#374151', outline: 'none' }}
              >
                <option value="">选择…</option>
                {corrTrackItems.map((it) => <option key={it.ref} value={it.ref}>{it.ref}{it.text ? ` · ${it.text.slice(0, 14)}` : ''}</option>)}
              </select>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>{corrType === 'subtitle_shift' ? '选择要平移的字幕句' : '选择要调整的场景'}</Typography>
            </Box>
          </Stack>
          <Stack direction="row" spacing={1} alignItems="center">
            <Typography variant="caption" sx={{ width: 64, fontWeight: 700, color: '#8a91a0', flexShrink: 0 }}>Delta</Typography>
            <TextField size="small" type="number" step="0.1" value={corrDelta} onChange={(e) => { setCorrDelta(parseFloat(e.target.value) || 0); setCorrPreview(null) }} sx={{ width: 140 }} />
            <Typography variant="caption" color="text.secondary">秒（负值 = 提前/缩短）</Typography>
          </Stack>
          {corrPreview && <Alert icon={<InfoRounded fontSize="small" />} severity="info" sx={{ borderRadius: 2.5 }}>
            <Typography variant="body2" sx={{ fontWeight: 700 }}>Before: {fmtTime(corrPreview.before.start)} - {fmtTime(corrPreview.before.end)}　→　After: {fmtTime(corrPreview.after.start)} - {fmtTime(corrPreview.after.end)}</Typography>
            <Typography variant="caption">base timeline v{corrPreview.base_version} · {CORR_TYPES.find((x) => x.key === corrType)?.desc}</Typography>
          </Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setCorrOpen(false)} disabled={busy !== null}>取消</Button>
        <Button variant="outlined" startIcon={busy === 'corrPreview' ? <CircularProgress size={13} /> : <VisibilityRounded />} onClick={runCorrPreview} disabled={busy !== null || !corrTarget} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Preview</Button>
        <Button variant="contained" startIcon={busy === 'corrCreate' ? <CircularProgress size={14} color="inherit" /> : <CheckRounded />} onClick={createCorrection} disabled={busy !== null || !corrTarget || !corrPreview} sx={{ bgcolor: '#626ed1' }}>Create Correction</Button>
      </DialogActions>
    </Dialog>

    {/* C-083：Change Proposal——修改闭环（AI 只产候选，落盘需人工确认） */}
    <Dialog open={modOpen} onClose={() => setModOpen(false)} fullWidth maxWidth="sm">
      <DialogTitle>Change Proposal<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>修改闭环 · AI 只产候选，落盘需人工确认（C-083）</Box></DialogTitle>
      <DialogContent>{modProp && <Stack spacing={1.6}>
        <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
          <Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>Target</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>{modProp.target.level} · {modProp.target.ref} — {modProp.target.label}</Typography>
          <Typography variant="body2" sx={{ mt: .6, fontSize: 12.5 }}>Change Intent：{modProp.change_intent}</Typography>
          <Typography variant="body2" sx={{ mt: .3, fontSize: 12.5 }}>Operation：{modProp.operation}</Typography>
        </Paper>
        <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
          <Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>Expected Impact</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: .4, fontSize: 12.5 }}>
            Scenes：{modProp.expected_impact.scenes.join('、') || '—'}
            {modProp.expected_impact.timeline_sec.length > 0 && <> · Timeline：{modProp.expected_impact.timeline_sec.join('、')}</>}
            {modProp.expected_impact.voice_regeneration && ' · Voice 重生成'}
            {modProp.expected_impact.artifacts_stale.length > 0 && <> · 失效：{modProp.expected_impact.artifacts_stale.join('、')}</>}
          </Typography>
        </Paper>
        <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
          <Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>候选修改（{Object.keys(modProp.candidate).length} 段）</Typography>
          {Object.entries(modProp.candidate).map(([id, text]) => <Typography key={id} variant="body2" sx={{ mt: .6, fontSize: 12, color: '#3f4659', lineHeight: 1.5 }}><Box component="span" sx={{ fontWeight: 700, color: '#626ed1' }}>{id}</Box> · {text.slice(0, 120)}{text.length > 120 ? '…' : ''}</Typography>)}
        </Paper>
      </Stack>}</DialogContent>
      <DialogActions>
        <Button onClick={() => setModOpen(false)} disabled={busy !== null}>取消</Button>
        <Button variant="contained" startIcon={busy === 'modApprove' ? <CircularProgress size={14} color="inherit" /> : <CheckRounded />} onClick={approveModification} disabled={busy !== null} sx={{ bgcolor: '#626ed1' }}>批准并重新生成</Button>
      </DialogActions>
    </Dialog>
  </Box>
}

function App() {
  const [view, setView] = useState<View>('script'); const [selected, setSelected] = useState('001'); const [project, setProject] = useState('Claude Code 权限模式教程')
  const [projectAnchor, setProjectAnchor] = useState<HTMLElement | null>(null); const [createOpen, setCreateOpen] = useState(false); const [projectName, setProjectName] = useState('')
  const [materialOpen, setMaterialOpen] = useState(false); const [materialUrl, setMaterialUrl] = useState(''); const [materialFile, setMaterialFile] = useState<File | null>(null)
  const materialFileRef = useRef<HTMLInputElement>(null)
  const [projects, setProjects] = useState<{ name: string; workspace_path: string }[]>([])
  const [revisionStep, setRevisionStep] = useState<string | null>(null); const [intent, setIntent] = useState(''); const [revisionPreview, setRevisionPreview] = useState(false); const [confirm, setConfirm] = useState<'material' | 'approve' | 'reference' | null>(null)
  const [refNote, setRefNote] = useState(''); const [uploadTarget, setUploadTarget] = useState<{ requestId: string; file: File } | null>(null); const [referenceTarget, setReferenceTarget] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  // P1 #3：活动流初始为空——禁止 mock 事件冒充真实（C-085 truthfulness）；
  // 事件全部来自真实操作（emit）或 legacy SSE 投影
  const [activities, setActivities] = useState<Event[]>([])
  const [proj, setProj] = useState<Projection | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [live, setLive] = useState(false)
  const [proposal, setProposal] = useState<{ proposal_id: string; impact_set?: string[]; payload?: { old_value: string; new_value: string } | null; validation?: RevisionValidation } | null>(null)
  const [srtText, setSrtText] = useState(''); const [srtOpen, setSrtOpen] = useState(false)
  const [voiceOpen, setVoiceOpen] = useState(false); const [voiceCands, setVoiceCands] = useState<Candidate[]>([])
  const [visualOpen, setVisualOpen] = useState(false); const [visualCands, setVisualCands] = useState<Candidate[]>([])
  const [sceneOpen, setSceneOpen] = useState(false)
  const [removeTarget, setRemoveTarget] = useState<{ material_id: string; title: string; impact: string; removed_facts: number; referenced_by: string[] } | null>(null)
  const [sceneProposal, setSceneProposal] = useState<{ proposal_id: string; type: string; purpose: string; selection?: { origin: string; intent: string } } | null>(null)
  const [finalizeOpen, setFinalizeOpen] = useState(false)
  const [finalizeInfo, setFinalizeInfo] = useState<{ proposal_id: string; summary: string; risk: string; dependencies: { artifact: string; version: number }[] } | null>(null)
  const loadState = useCallback(async () => {
    try {
      const r = await fetch(`${BACKEND}/api/state`)
      if (r.ok) {
        const p: Projection = await r.json()
        setProj(p)
        setLive(true)
        setSelected(prev => p.steps.some(s => s.id === prev) ? prev : (p.steps[0]?.id ?? prev))
      }
    } catch { /* 后端不可达 → 静态 fallback */ }
  }, [])
  const callTool = useCallback(async (name: string, body: Record<string, unknown> = {}) => {
    try {
      const r = await fetch(`${BACKEND}/api/tools/${name}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      const j = await r.json()
      if (j.ok || j.need_user_confirm) loadState()
      return j
    } catch { return null }
  }, [loadState])
  // C-078 A3：Legacy Runtime 访问条件化——旧视图（LEGACY_VIEWS）不可达时，
  // /api/state 轮询与 SSE 订阅不触发（旧 Runtime 不产生新数据；Workspace 不调用 legacy API）
  useEffect(() => { if (LEGACY_VIEWS.includes(view)) loadState() }, [view, loadState])
  useEffect(() => {
    if (!live || !LEGACY_VIEWS.includes(view)) return
    const es = new EventSource(`${BACKEND}/api/events`)
    es.onmessage = () => loadState()  // SSE 事件驱动投影刷新
    return () => es.close()
  }, [live, view, loadState])
  const stepCards: StepCardData[] = (proj?.steps ?? []).map(s => ({
        id: s.id,
        type: s.intent === 'show_impl' ? 'Code' : s.intent === 'show_relation' ? 'Flow' : 'Explain',
        duration: `${s.duration_sec}s`,
        status: proj.stale_view.includes('script') ? 'stale' : s.status,
        tone: (proj.stale_view.includes('script') ? 'warning' : s.status === 'approved' ? 'purple' : 'neutral') as Tone,
        copy: s.narration,
        icon: <MenuBookRounded />,
        keyMessage: s.key_message,
        visualHint: s.visual_hint,
        factCount: s.fact_refs.length,
        sceneType: s.scene_type,
      }))
  const pendingRevisionSteps = new Set((proj?.pending_proposals ?? []).filter((p) => p.type === 'revision').map((p) => p.target?.step_id))
  const streamEvents: Event[] = proj && proj.events.length
    ? proj.events.slice(-6).reverse().map(e => ({
        message: `${eventLabels[e.type] ?? e.type}${e.payload?.tool ? ` · ${e.payload.tool}` : ''}`,
        icon: eventIcon[e.type] ?? <TaskAltRounded />,
        time: '实时',
      }))
    : activities
  const emit = (message: string, icon: ReactNode = <TaskAltRounded />) => setActivities((current) => [{ message, icon, time: '刚刚' }, ...current].slice(0, 6))
  const openRevision = (id: string) => { setRevisionStep(id); setRevisionPreview(false); setIntent(''); setProposal(null) }
  const submitRevision = async () => {
    if (!intent.trim() || revisionStep === null) return
    // A-007：意图 → 候选生成（LLM 只产候选，不落盘）→ propose（Proposal 承载 candidate/validation）
    setBusy('revision')
    const c = await callTool('rewrite_script_step_narration', { step_id: revisionStep, intent: intent.trim() })
    if (c?.ok) {
      const p = await callTool('propose_revision', { step_id: revisionStep, field: 'narration', value: c.candidate.new_value })
      if (p?.need_user_confirm) {
        setProposal(p)
        setRevisionPreview(true)
      } else {
        emit(`修订提案失败：${p?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
      }
    } else if (c === null) {
      emit('后端不可达：候选生成暂不可用', <ErrorOutlineRounded />)
    } else {
      emit(`候选生成失败：${c.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    }
    setBusy(null)
  }
  const confirmRevision = async () => {
    if (proposal?.proposal_id) {
      await callTool('apply_revision', { proposal_id: proposal.proposal_id, confirmed: true })
      setProposal(null)
    } else {
      emit(`修订提案已创建 · Step ${revisionStep}`, <EditNoteRounded />)
    }
    setRevisionStep(null); setRevisionPreview(false); setIntent('')
  }
  const pendingRequestRef = useRef('')
  const materialAction = async (requestId: string, action: 'skip') => {
    const r = await callTool('resolve_material_request', { request_id: requestId, action, note: '占位符渲染', confirmed: true })
    if (r?.ok) emit(`素材请求 · ${requestId} 已跳过`, <ChevronRightRounded />)
    else emit(`素材请求失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
  }
  const onPickUpload = (requestId: string) => { pendingRequestRef.current = requestId; fileInputRef.current?.click() }
  const onFileChosen = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file && pendingRequestRef.current) { setUploadTarget({ requestId: pendingRequestRef.current, file }); setConfirm('material') }
    event.target.value = ''
  }
  const uploadFile = async () => {
    if (!uploadTarget) return
    const fd = new FormData()
    fd.append('request_id', uploadTarget.requestId)
    fd.append('file', uploadTarget.file)
    try {
      const r = await fetch(`${BACKEND}/api/upload`, { method: 'POST', body: fd })
      const j = await r.json()
      if (j.status) emit(`素材请求 · 已上传 ${uploadTarget.file.name}`, <AddPhotoAlternateRounded />)
      else emit(`上传失败：${j.error ?? '未知错误'}`, <ErrorOutlineRounded />)
      loadState()
    } catch { emit('后端不可达：上传失败', <ErrorOutlineRounded />) }
    setUploadTarget(null)
  }
  const onReference = (requestId: string) => { setReferenceTarget(requestId); setRefNote(''); setConfirm('reference') }
  const confirmReference = async () => {
    if (!referenceTarget) return
    const r = await callTool('resolve_material_request', { request_id: referenceTarget, action: 'reference', note: refNote.trim(), confirmed: true })
    if (r?.ok) emit('素材请求 · 示意已记录', <AutoAwesomeRounded />)
    else emit(`提供示意失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    setConfirm(null); setReferenceTarget(null)
  }
  const confirmApprove = async () => {
    const r = await callTool('approve_step', { step_id: selected, confirmed: true })
    if (r?.ok) emit(`批准确认 · Step ${selected} 已批准`, <CheckCircleRounded />)
    else emit(`批准失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    setConfirm(null)
  }
  const acceptOutline = async (proposalId: string) => {
    const creation = (proj?.pending_proposals ?? []).filter((p) => p.type === 'creation' && p.target?.artifact_id === 'outline')
    const idx = creation.findIndex((p) => p.proposal_id === proposalId)
    if (idx < 0) return
    const r = await callTool('select_outline', { version_index: idx, confirmed: true })
    if (r?.ok) emit(`大纲提案已接受 · v${r.version}`, <CheckCircleRounded />)
    else emit(`接受失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const rejectOutline = async (proposalId: string) => {
    const r = await callTool('reject_proposal', { proposal_id: proposalId, confirmed: true })
    if (r?.ok) emit('大纲提案已拒绝', <CloseRounded />)
    else emit(`拒绝失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const reviewFact = async (factId: string, excluded: boolean) => {
    const r = await callTool('review_knowledge_fact', { fact_id: factId, excluded, confirmed: true })
    if (r?.ok) emit(excluded ? `事实已移除 · ${factId}（大纲需重做）` : `事实已恢复 · ${factId}`, <PsychologyRounded />)
    else emit(`审阅失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
  }
  // ── 素材删除（分情况：fresh 刚导入 / chained 下游已引用）──
  const askRemoveMaterial = async (materialId: string) => {
    const r = await callTool('material_delete_preview', { material_id: materialId })
    if (r?.ok) setRemoveTarget(r)
    else emit(`删除影响查询失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
  }
  // ── 知识提取重试（失败态恢复：读回 head 快照后台重跑）──
  const retryExtraction = async (materialId: string) => {
    setBusy('retry-extract')
    try {
      const r = await fetch(`${BACKEND}/api/material/retry`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ material_id: materialId }),
      })
      const j = await r.json()
      if (j.ok) { emit(`重新提取知识 · ${materialId}（后台进行中）`, <PsychologyRounded />); loadState() }
      else emit(`重试失败：${j.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    } finally { setBusy(null) }
  }
  const confirmRemoveMaterial = async () => {
    if (!removeTarget) return
    const r = await callTool('remove_material', { material_id: removeTarget.material_id, confirmed: true })
    if (r?.ok) emit(`素材已删除 · ${r.title}（移除 ${r.removed_facts} 条事实，${r.impact === 'chained' ? '下游需重做' : '已恢复初始'}）`, <DeleteOutlineRounded />)
    else emit(`删除失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setRemoveTarget(null)
  }
  const proposeOutline = async (strategy: string) => {
    setBusy('outline')
    const r = await callTool('propose_outline', { strategy })
    if (r?.ok) emit(`大纲提案已生成 · ${strategy}（1 版）`, <DescriptionRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const selectedAudio = (proj?.audio_segments ?? []).find((s) => s.step_id === selected)
  const generateVoice = async () => {
    setBusy('audio')
    const r = await callTool('generate_audio', { step_id: selected })
    if (r?.ok) emit(`配音已生成 · ${r.artifact_id} v${r.version}`, <GraphicEqRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const selectedSubtitle = (proj?.subtitle_segments ?? []).find((s) => s.step_id === selected)
  const generateSubtitle = async () => {
    setBusy('subtitle')
    const r = await callTool('generate_subtitle', { step_id: selected })
    if (r?.ok) emit(`字幕已生成 · ${r.artifact_id} v${r.version}`, <SubtitlesRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const viewSrt = async () => {
    if (!selectedSubtitle) return
    try {
      const r = await fetch(`${BACKEND}/api/media/${selectedSubtitle.path}`)
      setSrtText(await r.text()); setSrtOpen(true)
    } catch { emit('SRT 读取失败：后端不可达', <ErrorOutlineRounded />) }
  }
  const fmtSec = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`
  const chooseVoice = async () => {
    setBusy('voice')
    const r = await callTool('propose_voice_identity', {})
    if (r?.need_user_confirm) { setVoiceCands(r.candidates ?? []); setVoiceOpen(true) }
    else emit(`声音候选失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const confirmVoice = async (c: Candidate) => {
    const r = await callTool('accept_voice_identity', { proposal_id: 'cr_voice_identity', voice_id: c.voice_id, confirmed: true })
    if (r?.ok) emit(`声音身份已选择 · ${c.persona}`, <GraphicEqRounded />)
    else emit(`确认失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setVoiceOpen(false)
  }
  const chooseVisual = async () => {
    setBusy('visual')
    const r = await callTool('propose_visual_direction', {})
    if (r?.need_user_confirm) { setVisualCands(r.candidates ?? []); setVisualOpen(true) }
    else emit(`视觉候选失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const confirmVisual = async (c: Candidate) => {
    const r = await callTool('accept_visual_direction', { proposal_id: 'cr_visual_direction', style: c.style, confirmed: true })
    if (r?.ok) emit(`视觉方向已选择 · ${c.style}`, <VisibilityRounded />)
    else emit(`确认失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setVisualOpen(false)
  }
  const loadProjects = useCallback(async () => {
    const r = await callTool('list_projects')
    if (r?.ok) setProjects(r.projects)
  }, [callTool])
  useEffect(() => { if (live) loadProjects() }, [live, loadProjects])
  const switchProject = async (path: string, name: string) => {
    const r = await callTool('open_project', { workspace_path: path })
    if (r?.ok) { setProject(name); emit(`会话恢复 · ${name}`, <DescriptionRounded />) }
    else emit(`切换项目失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setProjectAnchor(null)
  }
  const createProject = async () => {
    if (!projectName.trim()) return
    const r = await callTool('create_project', { project_name: projectName.trim() })
    if (r?.ok) { setProject(r.project_name); emit(`项目已创建 · ${r.project_name}`, <TaskAltRounded />); loadProjects() }
    else emit(`创建失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setCreateOpen(false); setProjectName('')
  }
  // ── C-038 E1：素材收集（B1 /api/material，provenance：不暴露本地路径）──
  const submitMaterial = async () => {
    const fd = new FormData()
    if (materialFile) fd.append('file', materialFile)
    else if (materialUrl.trim()) fd.append('url', materialUrl.trim())
    else return
    setBusy('material')
    try {
      const r = await fetch(`${BACKEND}/api/material`, { method: 'POST', body: fd })
      const j = await r.json()
      if (j.ok) { emit(`素材已收集 · ${j.title}（知识后台提取中）`, <AddPhotoAlternateRounded />); loadState() }
      else emit(`素材收集失败：${j.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    } catch { emit('后端不可达：素材收集失败', <ErrorOutlineRounded />) }
    setBusy(null); setMaterialOpen(false); setMaterialUrl(''); setMaterialFile(null)
  }
  // ── C-038 E2：生成脚本（前置：大纲已确认）──
  const generateScript = async () => {
    setBusy('script')
    const r = await callTool('write_script')
    if (r?.ok) emit(`脚本已生成 · v${r.version}`, <EditNoteRounded />)
    else emit(`脚本生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  // ── C-038 E3：场景生成与确认（Scene 独立 Decision Surface，C-031）──
  // 场景缺失 / 失效 / 不属于选中步 → 可生成（单场景资产按步覆盖，C-036 重新确认）
  const selectedStep = (proj?.steps ?? []).find((s) => s.id === selected)
  const sceneForSelected = !!(proj?.scene && proj.scene.step_id === selected && proj.scene_html)
  const sceneNote = proj?.scene
    ? (proj.scene.step_id === selected ? `场景 · Step ${proj.scene.step_id}` : `场景属于 Step ${proj.scene.step_id}——为该步生成场景后此处显示真实画面`)
    : '尚无场景——生成后此处显示真实画面'
  const sceneGenerateable = !!(proj && proj.assets.some(a => a.artifact_id === 'script') && (!proj.scene || proj.scene.stale || proj.scene.step_id !== selected))
  const proposeScene = async () => {
    setBusy('scene')
    const r = await callTool('propose_scene', { step_id: selected })
    if (r?.need_user_confirm) {
      setSceneProposal({ proposal_id: r.proposal_id, type: r.scene?.type ?? '', purpose: r.scene?.purpose ?? '', selection: r.selection })
      setSceneOpen(true)
    } else emit(`场景候选失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const confirmScene = async () => {
    if (!sceneProposal) return
    const r = await callTool('accept_scene', { proposal_id: sceneProposal.proposal_id, confirmed: true })
    if (r?.ok) emit(`场景已确认 · v${r.version}`, <VideoCameraBackRounded />)
    else emit(`场景确认失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setSceneOpen(false); setSceneProposal(null)
  }
  // ── C-038 E4：导出（高风险两段式：propose → 确认 → apply，E-001~E-005）──
  const proposeFinalize = async () => {
    setBusy('finalize')
    const r = await callTool('propose_finalize')
    if (r?.need_user_confirm) {
      setFinalizeInfo({ proposal_id: r.proposal_id, summary: r.summary ?? '', risk: r.risk ?? 'high', dependencies: r.dependencies ?? [] })
      setFinalizeOpen(true)
    } else emit(`导出方案失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setBusy(null)
  }
  const confirmFinalize = async () => {
    if (!finalizeInfo) return
    const r = await callTool('apply_finalize', { proposal_id: finalizeInfo.proposal_id, confirmed: true })
    if (r?.ok) emit(`已导出 · final v${r.version}`, <CheckCircleRounded />)
    else emit(`导出失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setFinalizeOpen(false); setFinalizeInfo(null)
  }
  return <Box sx={{ height: '100vh', display: 'flex', flexDirection: 'column', bgcolor: '#f8f9fc', color: '#242938', overflow: 'hidden' }}><Box component="header" sx={{ height: 66, px: { xs: 2, md: 4 }, display: 'flex', alignItems: 'center', justifyContent: 'space-between', bgcolor: 'rgba(255,255,255,.86)', borderBottom: '1px solid #e9ebf2', backdropFilter: 'blur(16px)', flexShrink: 0 }}><Stack direction="row" spacing={{ xs: 1.5, md: 4 }} alignItems="center"><Stack direction="row" spacing={1.1} alignItems="center"><Box sx={{ width: 29, height: 29, borderRadius: 2, bgcolor: '#6366f1', color: 'white', display: 'grid', placeItems: 'center' }}><PlayArrowRounded sx={{ fontSize: 18 }} /></Box><Typography sx={{ fontWeight: 900, letterSpacing: -.5, fontSize: { xs: 14, md: 16 } }}>CodeNarrator</Typography></Stack><Divider orientation="vertical" flexItem sx={{ display: { xs: 'none', md: 'block' }, height: 27 }} /><Button endIcon={<ArrowDropDownRounded />} onClick={(event) => setProjectAnchor(event.currentTarget)} sx={{ color: '#555e72', fontWeight: 700, textTransform: 'none', minWidth: 0, maxWidth: { xs: 170, md: 'none' }, overflow: 'hidden', whiteSpace: 'nowrap' }}>{project}</Button><Menu anchorEl={projectAnchor} open={Boolean(projectAnchor)} onClose={() => setProjectAnchor(null)}>{projects.map((p) => <MenuItem key={p.workspace_path} onClick={() => switchProject(p.workspace_path, p.name)}>{p.name}</MenuItem>)}<Divider sx={{ my: .5 }} /><MenuItem onClick={() => { setProjectAnchor(null); setCreateOpen(true) }}><strong>＋</strong>&nbsp; 新建项目</MenuItem></Menu></Stack><Stack direction="row" spacing={1.2} alignItems="center"><IconButton size="small" onClick={() => emit('通知查看已打开', <NotificationsNoneRounded />)} sx={{ color: '#82899a' }}><NotificationsNoneRounded /></IconButton><Avatar sx={{ width: 32, height: 32, bgcolor: '#252a3c', fontSize: 12, fontWeight: 800 }}>L</Avatar></Stack></Box><Box sx={{ flex: 1, minHeight: 0, display: 'flex' }}><Box component="nav" aria-label="工作区导航" sx={{ width: { xs: 68, md: 84 }, flexShrink: 0, borderRight: '1px solid #e9ebf2', bgcolor: 'rgba(255,255,255,.86)', py: 2, px: 1, display: 'flex', flexDirection: 'column', gap: .6 }}>{NAV_ITEMS.map(([key, label, icon]) => <Button key={key} fullWidth onClick={() => setView(key)} sx={{ borderRadius: 2, px: .6, py: 1.1, display: 'flex', flexDirection: 'column', gap: .45, minWidth: 0, textTransform: 'none', color: view === key ? '#4e5ac3' : '#7c8496', bgcolor: view === key ? '#eef0ff' : 'transparent', fontWeight: 700, '&:hover': { bgcolor: view === key ? '#e6e9ff' : '#f3f5f9' } }}><Box component="span" sx={{ display: 'grid', placeItems: 'center' }}>{icon}</Box><Typography sx={{ fontSize: 10.5, fontWeight: 700, lineHeight: 1.2 }}>{label}</Typography></Button>)}</Box><Box sx={{ flex: 1, minWidth: 0, overflowY: 'auto', px: { xs: 2.2, md: 3.2 }, py: 2.6 }}><Box sx={{ p: { xs: 2.2, md: 3.5 }, minWidth: 0 }}>{view === 'overview' && <Overview emit={emit} proj={proj} busy={busy} onNavigate={setView} onPickUpload={onPickUpload} onReference={onReference} onSkipMaterial={(id) => materialAction(id, 'skip')} onAcceptOutline={acceptOutline} onRejectOutline={rejectOutline} onProposeOutline={proposeOutline} onAddMaterial={() => setMaterialOpen(true)} onReviewFact={reviewFact} onRemoveMaterial={askRemoveMaterial} onRetryExtraction={retryExtraction} onGenerateScript={generateScript} onGenerateScene={() => setView('scene')} onProposeFinalize={proposeFinalize} />}{view === 'review' && <Box><SectionHeading eyebrow="内容审阅 · 02" title="步骤审阅" detail="审阅器：只读查看旁白、视觉意图与时长。" action={<Chip label="无直接编辑" sx={{ bgcolor: '#f3f5f8', color: '#6b7280' }} />} /><Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(300px,.9fr) minmax(380px,1.1fr)' }, gap: 2.2 }}><Stack spacing={1.4} sx={{ maxHeight: { lg: 'calc(100vh - 285px)' }, overflowY: { lg: 'auto' }, pr: { lg: 1 }, '&::-webkit-scrollbar': { width: 6 }, '&::-webkit-scrollbar-thumb': { bgcolor: '#d5d8e3', borderRadius: 3 } }}>{stepCards.length ? stepCards.map((step) => <Box key={step.id}><StepCard step={step} selected={selected === step.id} onSelect={() => setSelected(step.id)} onRevision={() => openRevision(step.id)} onApprove={() => { setSelected(step.id); setConfirm('approve') }} pending={pendingRevisionSteps.has(step.id)} /></Box>) : <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Typography sx={{ fontWeight: 800 }}>尚无脚本步骤</Typography><Typography variant="body2" color="text.secondary" sx={{ mt: .6, lineHeight: 1.6 }}>先在总览页完成「素材 → 大纲候选 → 生成脚本」，这里才会出现可审阅的步骤。</Typography></Paper>}</Stack><Paper variant="outlined" sx={{ p: { xs: 1.5, md: 2.2 }, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)', height: 'fit-content' }}><Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}><Box><Typography sx={{ fontWeight: 800 }}>预览画布</Typography><Typography variant="caption" color="text.secondary">当前选中 Step {selected} · 只读观察</Typography></Box><Tooltip title="M1 禁止画面直接操作"><VisibilityRounded sx={{ color: '#7e8799' }} /></Tooltip></Stack>{sceneForSelected ? <PreviewCanvas step={selected} compact html={proj.scene_html} /> : <PreviewCanvas step={selected} compact note={sceneNote}>{selectedStep && <StepIntentPreview step={selectedStep} note={sceneNote} />}</PreviewCanvas>}{proj?.stale_view.includes('script') ? <Alert icon={<WarningAmberRounded fontSize="small" />} severity="warning" sx={{ mt: 2, borderRadius: 2.5 }}>脚本已失效——素材变化导致依赖失效，需重新生成。</Alert> : null}</Paper></Box></Box>}{view === 'scene' && <Box><SectionHeading eyebrow="观察模式 · 03" title="场景预览" detail="每步一场景：选择脚本步骤，查看该步骤的画面渲染。" action={<Chip icon={<VisibilityRounded />} label="只读观察" sx={{ bgcolor: '#eef0ff', color: '#5965c7', fontWeight: 700 }} />} /><Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1.3fr) minmax(330px, .7fr)' }, gap: 2.2, alignItems: 'start' }}><Paper variant="outlined" sx={{ p: { xs: 1.5, md: 2.6 }, borderRadius: 4, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Stack direction="row" spacing={1} sx={{ mb: 1.5 }} alignItems="center"><Typography variant="body2" color="text.secondary">选择单步：</Typography>{(proj?.steps ?? []).map((step) => <Button key={step.id} size="small" variant={selected === step.id ? 'contained' : 'outlined'} onClick={() => setSelected(step.id)} sx={{ minWidth: 54, bgcolor: selected === step.id ? '#626ed1' : undefined }}>{step.id}</Button>)}{(proj?.steps ?? []).length === 0 && <Typography variant="body2" color="text.secondary" sx={{ ml: 1 }}>尚无步骤——先在总览页完成「大纲候选 → 生成脚本」。</Typography>}<Box sx={{ flex: 1 }} />{sceneGenerateable && <Button size="small" variant="contained" startIcon={busy === 'scene' ? <CircularProgress size={14} color="inherit" /> : <VideoCameraBackRounded />} onClick={proposeScene} disabled={busy !== null} sx={{ bgcolor: '#626ed1' }}>{busy === 'scene' ? '生成中（LLM 约 10~30 秒）…' : `为 Step ${selected} 生成场景`}</Button>}</Stack>{sceneForSelected ? <PreviewCanvas step={selected} html={proj.scene_html} /> : <PreviewCanvas step={selected} note={sceneNote}>{selectedStep && <StepIntentPreview step={selectedStep} note={sceneNote} />}</PreviewCanvas>}<Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" spacing={1} sx={{ mt: 2.2 }}><Box><Typography sx={{ fontWeight: 800 }}>Scene · {proj?.scene ? `属于 Step ${proj.scene.step_id}` : `关联 Step ${selected}`}</Typography><Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>{proj?.scene ? `当前版本 v${proj.scene.version} · ${sceneTypeLabels[proj.scene.type] ?? proj.scene.type}` : '尚未生成场景——为选中步生成后此处显示真实画面'}</Typography></Box><Stack direction="row" spacing={1} alignItems="center">{proj?.scene && <StatusChip label={proj.scene.stale ? 'stale' : 'ready'} tone={proj.scene.stale ? 'warning' : 'success'} />}<Button size="small" startIcon={<EditNoteRounded />} onClick={() => openRevision(selected)} disabled={busy !== null} sx={{ color: '#626ed1' }}>请求修订</Button></Stack></Stack><Divider sx={{ my: 2 }} />{(proj?.asset_requirements ?? []).map((req) => <Stack key={req.asset_id} direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }} sx={{ mb: 1.4 }}><Box sx={{ width: 38, height: 38, borderRadius: 2, bgcolor: '#fff0f0', color: '#d35661', display: 'grid', placeItems: 'center', flexShrink: 0 }}><ErrorOutlineRounded /></Box><Box sx={{ flex: 1 }}><Typography sx={{ fontSize: 13, fontWeight: 700 }}>需要素材：{req.description}</Typography><Typography variant="caption" color="text.secondary">引用自 Scene {req.referenced_by.join(', ')}——未响应时场景显示占位符。</Typography></Box><Button size="small" variant="outlined" onClick={() => setView('overview')} sx={{ borderColor: '#dfe2f0', color: '#626ed1' }}>前往总览处理</Button></Stack>)}</Paper><Stack spacing={1.6} sx={{ minWidth: 0 }}><Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}><Box sx={{ minWidth: 0 }}><Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>声音身份</Typography>{proj?.voice_identity ? <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{proj.voice_identity.identity.persona} · {proj.voice_identity.identity.voice_id}{Object.keys(proj.voice_identity.expressions).length > 0 && ` · ${Object.keys(proj.voice_identity.expressions).length} 处情绪覆盖`}</Typography> : <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>尚未选择——人工决策（M3）</Typography>}</Box><Button size="small" variant="outlined" startIcon={busy === 'voice' ? <CircularProgress size={13} color="inherit" /> : <GraphicEqRounded />} onClick={chooseVoice} disabled={busy !== null} sx={{ flexShrink: 0, borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'voice' ? '候选生成中…' : '选择'}</Button></Stack></Paper><Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}><Box sx={{ minWidth: 0 }}><Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>视觉方向</Typography>{proj?.visual_direction ? <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{proj.visual_direction.style} · {proj.visual_direction.desc}</Typography> : <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>依赖已确认 Scene（C-036 锚点）</Typography>}</Box><Button size="small" variant="outlined" startIcon={busy === 'visual' ? <CircularProgress size={13} color="inherit" /> : <VisibilityRounded />} onClick={chooseVisual} disabled={busy !== null} sx={{ flexShrink: 0, borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'visual' ? '候选生成中…' : '选择'}</Button></Stack></Paper><Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}><Box sx={{ minWidth: 0 }}><Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>配音 · Step {selected}</Typography>{selectedAudio ? <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>预计 {selectedAudio.expected}s / 实际 {selectedAudio.actual}s · {selectedAudio.voice_id}</Typography> : <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>生成配音（TTS 音频；Storyboard → Media 生产链）</Typography>}</Box><Button size="small" variant="contained" startIcon={busy === 'audio' ? <CircularProgress size={13} color="inherit" /> : <GraphicEqRounded />} onClick={generateVoice} disabled={busy !== null} sx={{ flexShrink: 0, bgcolor: '#626ed1' }}>{busy === 'audio' ? '生成中…' : '生成配音'}</Button></Stack>{selectedAudio && <Box sx={{ mt: 1.5, borderRadius: 2.5, bgcolor: '#f4f6fb', p: 1.5 }}><audio controls src={`${BACKEND}/api/media/${selectedAudio.path}`} style={{ width: '100%' }} /></Box>}</Paper><Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}><Box sx={{ minWidth: 0 }}><Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>字幕 · Step {selected}</Typography>{selectedSubtitle ? <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{selectedSubtitle.segment_count} 段 · {fmtSec(selectedSubtitle.start)}–{fmtSec(selectedSubtitle.end)} · {selectedSubtitle.format.toUpperCase()}</Typography> : <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>从音频边界派生（唯一时间源）</Typography>}</Box><Stack direction="row" spacing={1} flexShrink={0}>{selectedSubtitle && <Button size="small" variant="outlined" startIcon={<VisibilityRounded />} onClick={viewSrt} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>查看 SRT</Button>}<Button size="small" variant="contained" startIcon={busy === 'subtitle' ? <CircularProgress size={13} color="inherit" /> : <SubtitlesRounded />} onClick={generateSubtitle} disabled={busy !== null} sx={{ bgcolor: '#626ed1' }}>{busy === 'subtitle' ? '生成中…' : '生成字幕'}</Button></Stack></Stack></Paper></Stack></Box></Box>}{view === 'script' && <ScriptWorkspaceView emit={emit} />}{view === 'settings' && <SettingsPanel />}</Box></Box><ActivityStream activities={streamEvents} /></Box><Dialog open={revisionStep !== null && !revisionPreview} onClose={() => setRevisionStep(null)} fullWidth maxWidth="sm"><DialogTitle sx={{ fontWeight: 800 }}>修订请求 · Step {revisionStep}</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>输入修改意图与约束；这不是内容编辑框。</Typography><TextField autoFocus fullWidth multiline minRows={4} placeholder="例如：更口语化，并压缩到 6 秒。" value={intent} onChange={(event) => setIntent(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setRevisionStep(null)}>取消</Button><Button variant="contained" startIcon={<SendRounded />} onClick={submitRevision} disabled={!intent.trim()} sx={{ bgcolor: '#626ed1' }}>生成候选并查看影响</Button></DialogActions></Dialog><Dialog open={revisionStep !== null && revisionPreview} onClose={() => setRevisionStep(null)} fullWidth maxWidth="sm"><DialogTitle sx={{ fontWeight: 800 }}>变更预览 · Step {revisionStep}</DialogTitle><DialogContent><ChangePreviewPanel stepId={revisionStep ?? ''} onCancel={() => setRevisionStep(null)} onConfirm={confirmRevision} onRegenerate={submitRevision} payload={proposal?.payload} validation={proposal?.validation} impact={proposal?.impact_set?.map(i => `${i.charAt(0).toUpperCase()}${i.slice(1)} · ${impactLabels[i] ?? i}`) ?? impactSet} /></DialogContent></Dialog><Dialog open={removeTarget !== null} onClose={() => setRemoveTarget(null)}><DialogTitle>删除素材<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>破坏性动作 · 需确认</Box></DialogTitle><DialogContent>{removeTarget && <><Alert icon={<WarningAmberRounded fontSize="small" />} severity={removeTarget.impact === 'chained' ? 'error' : 'warning'} sx={{ borderRadius: 2.5 }}>{removeTarget.impact === 'chained' ? `该素材的 ${removeTarget.removed_facts} 条事实已被大纲引用（${(removeTarget.referenced_by ?? []).join('、')}）——删除后素材、大纲、脚本、场景、配音全部需重做。` : `该素材刚导入，${removeTarget.removed_facts} 条事实尚未进入大纲——删除后素材与事实移除；已生成的大纲需重新生成。`}</Alert><Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>将删除素材「{removeTarget.title}」及其全部事实，此操作不可撤销。</Typography></>}</DialogContent><DialogActions><Button onClick={() => setRemoveTarget(null)}>取消</Button><Button variant="contained" color="error" startIcon={<DeleteOutlineRounded />} onClick={confirmRemoveMaterial}>确认删除</Button></DialogActions></Dialog><input ref={fileInputRef} type="file" style={{ display: 'none' }} onChange={onFileChosen} /><Dialog open={confirm === 'material'} onClose={() => setConfirm(null)}><DialogTitle>确认上传人工素材</DialogTitle><DialogContent><Typography color="text.secondary">{uploadTarget ? `上传 ${uploadTarget.file.name} → workspace/assets/，请求转为已解决。` : '上传动作需要确认。'}</Typography></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={uploadFile} sx={{ bgcolor: '#626ed1' }}>确认上传</Button></DialogActions></Dialog><Dialog open={confirm === 'reference'} onClose={() => setConfirm(null)} fullWidth maxWidth="sm"><DialogTitle>提供示意</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>补充描述 / URL / 示例说明——这是人工补充信息，不创建素材资产（P1 契约）。</Typography><TextField autoFocus fullWidth multiline minRows={3} placeholder="例如：类似工业机械臂结构图，参考 https://…" value={refNote} onChange={(event) => setRefNote(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={confirmReference} disabled={!refNote.trim()} sx={{ bgcolor: '#626ed1' }}>记录示意</Button></DialogActions></Dialog><Dialog open={confirm === 'approve'} onClose={() => setConfirm(null)}><DialogTitle>确认批准 Step {selected}</DialogTitle><DialogContent><Typography color="text.secondary">确认操作将提交批准确认（Step 状态转移：草稿 → 已批准，不产生新版本）；已批准步若被波及，会显示待确认重写。</Typography></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={confirmApprove} sx={{ bgcolor: '#626ed1' }}>确认批准</Button></DialogActions></Dialog><Dialog open={createOpen} onClose={() => setCreateOpen(false)}><DialogTitle>新建项目</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>输入项目名称——引导程序将经项目服务初始化 workspace 骨架（运行时初始化，非向导）。</Typography><TextField autoFocus fullWidth label="项目名称" value={projectName} onChange={(event) => setProjectName(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setCreateOpen(false)}>取消</Button><Button variant="contained" onClick={createProject} disabled={!projectName.trim()} sx={{ bgcolor: '#626ed1' }}>创建项目</Button></DialogActions></Dialog><Dialog open={materialOpen} onClose={() => { if (busy !== 'material') setMaterialOpen(false) }} fullWidth maxWidth="sm"><DialogTitle>添加素材<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>素材池入口 · 原始内容不进 LLM 上下文（WF 3.1）</Box></DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>放入 GitHub 仓库 URL 或 Markdown 直链；或上传本地文件。收集立即完成，知识摘要后台提取（约 10~30 秒，②知识卡会显示进度，可先做别的）。</Typography><TextField fullWidth label="URL（GitHub 仓库 / Markdown 直链）" placeholder="https://github.com/user/repo" value={materialUrl} onChange={(event) => setMaterialUrl(event.target.value)} disabled={materialFile !== null || busy === 'material'} sx={{ mb: 1.5 }} /><Stack direction="row" spacing={1.5} alignItems="center"><Button variant="outlined" startIcon={<AddPhotoAlternateRounded />} onClick={() => materialFileRef.current?.click()} disabled={materialUrl.trim() !== '' || busy === 'material'} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>选择文件</Button>{materialFile && <Typography variant="caption" color="text.secondary">{materialFile.name}</Typography>}{materialFile && <IconButton size="small" onClick={() => setMaterialFile(null)}><CloseRounded fontSize="small" /></IconButton>}</Stack></DialogContent><DialogActions><Button onClick={() => { setMaterialOpen(false); setMaterialUrl(''); setMaterialFile(null) }} disabled={busy !== null}>取消</Button><Button variant="contained" startIcon={busy === 'material' ? <CircularProgress size={14} color="inherit" /> : <AddPhotoAlternateRounded />} onClick={submitMaterial} disabled={busy !== null || (!materialUrl.trim() && !materialFile)} sx={{ bgcolor: '#626ed1' }}>{busy === 'material' ? '正在收集…' : '收集素材'}</Button></DialogActions></Dialog><input ref={materialFileRef} type="file" style={{ display: 'none' }} onChange={(event) => { setMaterialFile(event.target.files?.[0] ?? null); event.target.value = '' }} /><Dialog open={srtOpen} onClose={() => setSrtOpen(false)} fullWidth maxWidth="sm"><DialogTitle>SRT · Step {selected}<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>只读查看 · 无字幕编辑（M4 范围）</Box></DialogTitle><DialogContent><Box component="pre" sx={{ fontFamily: 'Consolas, monospace', fontSize: 12.5, bgcolor: '#f4f6fb', borderRadius: 2, p: 2, m: 0, whiteSpace: 'pre-wrap', maxHeight: 380, overflowY: 'auto' }}>{srtText}</Box></DialogContent><DialogActions><Button onClick={() => setSrtOpen(false)}>关闭</Button></DialogActions></Dialog><Dialog open={voiceOpen} onClose={() => setVoiceOpen(false)} fullWidth maxWidth="sm"><DialogTitle>声音身份 · 选择声音身份<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>创作决策 · 人工选择</Box></DialogTitle><DialogContent><Stack spacing={1.2}>{voiceCands.map((c) => <Paper key={c.voice_id} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>{c.persona}</Typography><Typography variant="caption" color="text.secondary">{c.voice_id} · {c.desc}</Typography></Box><Button size="small" variant="contained" onClick={() => confirmVoice(c)} sx={{ bgcolor: '#626ed1' }}>采用</Button></Stack></Paper>)}</Stack></DialogContent></Dialog><Dialog open={visualOpen} onClose={() => setVisualOpen(false)} fullWidth maxWidth="sm"><DialogTitle>视觉方向 · 选择视觉方向<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>依赖已确认 Scene（C-036）</Box></DialogTitle><DialogContent><Stack spacing={1.2}>{visualCands.map((c) => <Paper key={c.style} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>{c.style}</Typography><Typography variant="caption" color="text.secondary">{c.desc}</Typography></Box><Button size="small" variant="contained" onClick={() => confirmVisual(c)} sx={{ bgcolor: '#626ed1' }}>采用</Button></Stack></Paper>)}</Stack></DialogContent></Dialog><Dialog open={sceneOpen} onClose={() => setSceneOpen(false)} fullWidth maxWidth="sm"><DialogTitle>场景候选 · Step {selected}<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>创建决策 · 人工确认（C-027）</Box></DialogTitle><DialogContent><Stack spacing={1.2}>{sceneProposal && <Paper variant="outlined" sx={{ p: 1.8, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}><Box sx={{ minWidth: 0 }}><Stack direction="row" spacing={1} alignItems="center"><Typography sx={{ fontWeight: 700, fontSize: 14 }}>{sceneTypeLabels[sceneProposal.type] ?? sceneProposal.type}</Typography><StatusChip label={sceneProposal.type} tone="info" /></Stack><Typography variant="body2" color="text.secondary" sx={{ mt: .8, lineHeight: 1.6 }}>{sceneProposal.purpose}</Typography></Box></Stack></Paper>}{sceneProposal?.selection && <Typography variant="caption" color="text.secondary">选择依据：{sceneProposal.selection.origin === 'declared' ? '声明意图' : '启发式匹配'} · intent {sceneProposal.selection.intent}</Typography>}<Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .5 }}>确认后创建 scene 资产（Human Decision → Artifact Version，C-036 Rule 4）；有场景后走修订流，不重复创建。</Typography></Stack></DialogContent><DialogActions><Button onClick={() => { setSceneOpen(false); setSceneProposal(null) }}>取消</Button><Button variant="contained" startIcon={<VideoCameraBackRounded />} onClick={confirmScene} sx={{ bgcolor: '#626ed1' }}>确认生成场景</Button></DialogActions></Dialog><Dialog open={finalizeOpen} onClose={() => setFinalizeOpen(false)} fullWidth maxWidth="sm"><DialogTitle>导出确认<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>高风险决策 · 人工确认（C-037）</Box></DialogTitle><DialogContent><Stack spacing={1.4}>{finalizeInfo && <><Alert icon={<WarningAmberRounded fontSize="small" />} severity="warning" sx={{ borderRadius: 2.5 }}>风险：{finalizeInfo.risk === 'high' ? '高' : finalizeInfo.risk}——将锁定当前资产版本并导出最终产物，确认后不可回退。</Alert><Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>导出方案</Typography><Typography variant="body2" color="text.secondary" sx={{ mt: .6, lineHeight: 1.6 }}>{finalizeInfo.summary}</Typography></Paper><Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>依赖资产（{finalizeInfo.dependencies.length} 项，版本锁定）</Typography><Stack spacing={.5} sx={{ mt: .7 }}>{finalizeInfo.dependencies.map((d) => <Stack direction="row" spacing={1} alignItems="center" key={d.artifact}><CheckCircleRounded sx={{ fontSize: 15, color: '#6973d3' }} /><Typography variant="body2" sx={{ fontSize: 12.5 }}>{d.artifact} · v{d.version}</Typography></Stack>)}</Stack></Paper></>}</Stack></DialogContent><DialogActions><Button onClick={() => { setFinalizeOpen(false); setFinalizeInfo(null) }}>取消</Button><Button variant="contained" startIcon={<CheckCircleRounded />} onClick={confirmFinalize} sx={{ bgcolor: '#626ed1' }}>确认导出</Button></DialogActions></Dialog></Box>
}
export default App
