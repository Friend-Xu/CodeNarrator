import { useCallback, useEffect, useRef, useState, type ChangeEvent, type ReactNode } from 'react'
import {
  Alert, Avatar, Box, Button, Card, CardContent, Chip, Dialog, DialogActions,
  DialogContent, DialogTitle, Divider, IconButton, LinearProgress, Menu, MenuItem,
  Paper, Stack as MuiStack, Tab, Tabs, TextField, Tooltip, Typography,
} from '@mui/material'
import {
  AddPhotoAlternateRounded, ArrowDropDownRounded, AutoAwesomeRounded,
  CheckCircleRounded, CheckRounded, ChevronRightRounded, CloseRounded, CodeRounded,
  DescriptionRounded, EditNoteRounded, ErrorOutlineRounded, GraphicEqRounded,
  ImageRounded, LayersRounded, MenuBookRounded, NotificationsNoneRounded,
  PlayArrowRounded, PsychologyRounded, SendRounded, SmartToyRounded,
  SubtitlesRounded, TaskAltRounded, VideoCameraBackRounded, VisibilityRounded,
  WarningAmberRounded,
} from '@mui/icons-material'

type View = 'overview' | 'review' | 'scene'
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
const steps: StepCardData[] = [
  { id: '001', type: 'Explain', duration: '08s', status: '已批准', tone: 'purple' as Tone, copy: 'Claude Code 提供了六种权限模式，帮助你在安全与效率之间找到平衡。', icon: <MenuBookRounded /> },
  { id: '002', type: 'Code', duration: '12s', status: '草稿', tone: 'neutral' as Tone, copy: '通过 permissionMode 配置访问级别，让每一次工具调用都清晰可见。', icon: <CodeRounded /> },
  { id: '003', type: 'Explain', duration: '10s', status: '待审阅', tone: 'warning' as Tone, copy: '接下来，我们用一个简单的例子演示如何开启安全模式。', icon: <LayersRounded /> },
]
const impactSet = ['Scene 003 · 画面', 'Audio 003 · 配音', 'Subtitle 003 · 字幕']

type StepCardData = { id: string; type: string; duration: string; status: string; tone: Tone; copy: string; icon: ReactNode }

// ── 后端对接数据层（M1：静态 seed 降级为 fallback，后端可达时用真实投影）──
const BACKEND = 'http://127.0.0.1:8000'

type AssetView = { artifact_id: string; version: number; status: string; stale: boolean }
type StepView = { id: string; narration: string; duration_sec: number; intent: string; status: string }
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
  scene: { type: string; version: number } | null
}

const eventIcon: Record<string, ReactNode> = {
  GenerationStarted: <AutoAwesomeRounded />,
  ProposalCreated: <DescriptionRounded />,
  MaterialRequested: <AddPhotoAlternateRounded />,
  ValidationCompleted: <PsychologyRounded />,
  VersionCreated: <CheckCircleRounded />,
  SessionResumed: <TaskAltRounded />,
  ErrorOccurred: <ErrorOutlineRounded />,
}
const assetCardsDef: [string, string, ReactNode][] = [
  ['material', '素材', <ImageRounded />],
  ['knowledge', '知识', <PsychologyRounded />],
  ['outline', '大纲', <DescriptionRounded />],
  ['script', '脚本', <EditNoteRounded />],
  ['scene', '场景', <VideoCameraBackRounded />],
]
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
  return <Chip size="small" label={label} icon={<Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: style.color }} />} sx={{ bgcolor: style.background, color: style.color, border: `1px solid ${style.border}`, fontWeight: 700, fontSize: 11, '& .MuiChip-icon': { ml: 1, mr: -0.5 } }} />
}
function SectionHeading({ eyebrow, title, detail, action }: { eyebrow: string; title: string; detail?: string; action?: ReactNode }) {
  return <Stack direction="row" justifyContent="space-between" alignItems="flex-end" sx={{ mb: 2.5, gap: 2 }}><Box><Typography sx={{ color: '#6973c9', fontWeight: 800, letterSpacing: 1.3, fontSize: 11, textTransform: 'uppercase' }}>{eyebrow}</Typography><Typography variant="h5" sx={{ mt: .45, fontWeight: 800, letterSpacing: -.6 }}>{title}</Typography>{detail && <Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>{detail}</Typography>}</Box>{action}</Stack>
}
function PreviewCanvas({ step = '001', compact = false }: { step?: string; compact?: boolean }) {
  return <Box aria-label={`Step ${step} 只读预览`} sx={{ borderRadius: 3, bgcolor: '#171a2a', p: { xs: 1.5, md: 2.2 }, aspectRatio: compact ? '16/9' : '16/8.6', minHeight: compact ? undefined : 270, display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative', overflow: 'hidden', boxShadow: 'inset 0 0 0 1px rgba(255,255,255,.08)' }}><Box sx={{ position: 'absolute', width: '70%', height: '160%', background: 'radial-gradient(ellipse, rgba(95,109,220,.30), transparent 64%)', transform: 'rotate(-20deg)' }} /><Stack sx={{ position: 'relative', width: '82%', color: 'white' }} spacing={1}><Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 25, height: 25, borderRadius: 1, bgcolor: '#7b86ee', display: 'grid', placeItems: 'center', fontSize: 13, fontWeight: 900 }}>C</Box><Typography sx={{ fontSize: 10, color: '#b9c0de', letterSpacing: 1.3 }}>CODENARRATOR / STEP {step}</Typography></Stack><Typography sx={{ fontSize: { xs: 17, md: 25 }, fontWeight: 800, maxWidth: 400, lineHeight: 1.25 }}>安全地使用<br /><Box component="span" sx={{ color: '#9da9ff' }}>Claude Code</Box></Typography><Box sx={{ width: '58%', height: 4, bgcolor: '#6d79e0', borderRadius: 3, mt: 1 }} /><Typography sx={{ fontSize: 10, color: '#9ca4c4', mt: 1 }}>权限模式 · 清晰 · 可控 · 高效</Typography></Stack><Typography sx={{ position: 'absolute', right: 16, bottom: 12, color: '#6e7694', fontSize: 10 }}>1080p PREVIEW</Typography></Box>
}
const requestTone: Record<string, Tone> = { open: 'warning', resolved: 'success', skipped: 'neutral' }
function MaterialRequestCard({ request, onUpload, onReference, onSkip }: { request: MaterialRequestView; onUpload: () => void; onReference: () => void; onSkip: () => void }) {
  const open = request.status === 'open'
  return <Card variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e7e9f1', boxShadow: '0 12px 34px rgba(50,58,110,.05)' }}><CardContent sx={{ p: { xs: 2.2, md: 3 }, '&:last-child': { pb: { xs: 2.2, md: 3 } } }}><Stack direction={{ xs: 'column', sm: 'row' }} spacing={2.2} alignItems={{ sm: 'center' }}><Box sx={{ width: 48, height: 48, borderRadius: 2.5, display: 'grid', placeItems: 'center', bgcolor: '#fff6e5', color: '#c67d1b', flexShrink: 0 }}><AddPhotoAlternateRounded /></Box><Box sx={{ flex: 1 }}><Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap"><Typography sx={{ fontWeight: 800 }}>需要素材：{request.description}</Typography><StatusChip label={request.status} tone={requestTone[request.status] ?? 'neutral'} /></Stack><Typography variant="body2" color="text.secondary" sx={{ mt: .7 }}>目标：Scene {request.target?.step_id ?? '?'} · {request.type}</Typography>{request.annotation && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>已补充：{request.annotation}</Typography>}</Box><Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap><Button size="small" variant="contained" startIcon={<AddPhotoAlternateRounded />} onClick={onUpload} disabled={!open} sx={{ bgcolor: '#626ed1' }}>上传</Button><Button size="small" variant="outlined" startIcon={<AutoAwesomeRounded />} onClick={onReference} disabled={!open} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>提供示意</Button><Button size="small" color="inherit" onClick={onSkip} disabled={!open} sx={{ color: '#9299a8' }}>跳过</Button></Stack></Stack></CardContent></Card>
}
function ProposalCard({ proposal, onAccept, onReject }: { proposal: ProposalView; onAccept: () => void; onReject: () => void }) {
  const payload = proposal.payload as { version_label?: string; strategy?: string; note?: string; outline?: { title?: string; chapters?: { title: string }[] } } | null
  return <Card variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e7e9f1', boxShadow: '0 12px 34px rgba(50,58,110,.05)' }}><CardContent sx={{ p: { xs: 2.2, md: 3 }, '&:last-child': { pb: { xs: 2.2, md: 3 } } }}><Stack direction={{ xs: 'column', sm: 'row' }} spacing={2.2} alignItems={{ sm: 'center' }}><Box sx={{ width: 48, height: 48, borderRadius: 2.5, display: 'grid', placeItems: 'center', bgcolor: '#eef0ff', color: '#6973d3', flexShrink: 0 }}><DescriptionRounded /></Box><Box sx={{ flex: 1 }}><Stack direction="row" spacing={1} alignItems="center"><Typography sx={{ fontWeight: 800 }}>大纲 Proposal · {payload?.version_label ?? proposal.proposal_id}</Typography><StatusChip label={proposal.status} tone="info" /></Stack><Typography variant="body2" color="text.secondary" sx={{ mt: .7 }}>策略：{payload?.strategy ?? '—'} · 全片结构影响 · 预计 5 分钟</Typography>{payload?.note && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>{payload.note}</Typography>}{payload?.outline?.chapters?.map((ch) => <Typography key={ch.title} variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>· {ch.title}</Typography>)}</Box><Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap><Button size="small" variant="contained" startIcon={<CheckRounded />} onClick={onAccept} sx={{ bgcolor: '#626ed1' }}>采用</Button><Button size="small" variant="outlined" startIcon={<CloseRounded />} onClick={onReject} sx={{ borderColor: '#e1e3eb', color: '#737b8e' }}>拒绝</Button></Stack></Stack></CardContent></Card>
}
function StepCard({ step, selected, onSelect, onRevision, onApprove, pending }: { step: StepCardData; selected: boolean; onSelect: () => void; onRevision: () => void; onApprove: () => void; pending?: boolean }) {
  return <Card variant="outlined" component="article" onClick={onSelect} sx={{ cursor: 'pointer', borderRadius: 3, borderColor: selected ? '#8c96ed' : '#e5e8f0', bgcolor: selected ? '#fafaff' : 'rgba(255,255,255,.78)', boxShadow: selected ? '0 8px 24px rgba(85,97,195,.10)' : 'none' }}><CardContent sx={{ p: 2.2, '&:last-child': { pb: 2.2 } }}><Stack direction="row" justifyContent="space-between" alignItems="flex-start"><Stack direction="row" spacing={1.2} alignItems="center"><Box sx={{ width: 32, height: 32, borderRadius: 1.8, bgcolor: toneStyles[step.tone].background, color: toneStyles[step.tone].color, display: 'grid', placeItems: 'center' }}>{step.icon}</Box><Box><Typography sx={{ fontWeight: 800, fontSize: 14 }}>Step {step.id}</Typography><Typography variant="caption" color="text.secondary">{step.type} · {step.duration} · narration / visual intent</Typography></Box></Stack><Stack direction="row" spacing={1} alignItems="center">{pending && <StatusChip label="待确认修订" tone="warning" />}<StatusChip label={step.status} tone={step.tone} /></Stack></Stack><Typography variant="body2" sx={{ mt: 2, lineHeight: 1.7, color: '#51596c' }}>“{step.copy}”</Typography><Typography variant="caption" color="text.secondary">Visual intent：安全配置界面与清晰提示层</Typography><Stack direction="row" spacing={1} sx={{ mt: 2 }}><Button size="small" startIcon={<EditNoteRounded />} onClick={(event) => { event.stopPropagation(); onRevision() }} sx={{ color: '#626ed1', px: 0 }}>Request Revision</Button><Button size="small" startIcon={<CheckRounded />} onClick={(event) => { event.stopPropagation(); onApprove() }} sx={{ color: '#16845b', px: 0 }}>Approve</Button></Stack></CardContent></Card>
}
function ChangePreviewPanel({ stepId, onCancel, onConfirm, onRegenerate, impact = impactSet, payload, validation, warning }: { stepId: string; onCancel: () => void; onConfirm: () => void; onRegenerate: () => void; impact?: string[]; payload?: { old_value: string; new_value: string } | null; validation?: RevisionValidation; warning?: string }) {
  return <Paper variant="outlined" sx={{ mt: 2, p: 2, borderRadius: 2.5, bgcolor: '#fafaff', borderColor: '#dfe3ff' }}><Typography sx={{ fontWeight: 800, fontSize: 14 }}>Change Preview · Step {stepId}</Typography><Typography variant="caption" color="text.secondary">只读影响范围投影，确认后才提交 Revision Proposal 并应用（禁止直接替换当前版本）。</Typography>{payload && <Box sx={{ mt: 1.6, p: 1.4, borderRadius: 2, bgcolor: '#fff', border: '1px solid #e4e7f1' }}><Typography variant="caption" color="text.secondary">narration 候选（old → new）</Typography><Typography variant="body2" sx={{ mt: .6, color: '#8b93a5', textDecoration: 'line-through' }}>{payload.old_value}</Typography><Typography variant="body2" sx={{ mt: .8, color: '#242938', fontWeight: 700 }}>{payload.new_value}</Typography></Box>}{warning && <Alert severity="info" sx={{ mt: 1.2, borderRadius: 2 }}>{warning}</Alert>}{validation && <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.2 }}>{Object.entries(validation).map(([key, value]) => <StatusChip key={key} label={`${validationLabels[key] ?? key} ${validationResult[value] ?? value}`} tone={validationTone[value] ?? 'neutral'} />)}</Stack>}<Typography sx={{ fontWeight: 800, fontSize: 13, mt: 2 }}>影响范围</Typography><Stack spacing={.7} sx={{ mt: .7 }}>{impact.map((item) => <Stack direction="row" spacing={1} alignItems="center" key={item}><CheckCircleRounded sx={{ fontSize: 16, color: '#6973d3' }} /><Typography variant="body2">{item}</Typography></Stack>)}</Stack><Stack direction="row" justifyContent="flex-end" spacing={1} sx={{ mt: 1.5 }}><Button size="small" onClick={onRegenerate}>重新生成候选</Button><Button size="small" onClick={onCancel}>取消</Button><Button size="small" variant="contained" onClick={onConfirm} sx={{ bgcolor: '#626ed1' }}>确认提交修订</Button></Stack></Paper>
}
function ActivityStream({ activities }: { activities: Event[] }) {
  return <Box component="aside" aria-label="ActivityStream" sx={{ height: '100%', bgcolor: 'rgba(255,255,255,.62)', borderLeft: { md: '1px solid #e8eaf1' }, p: { xs: 2, md: 2.3 } }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 30, height: 30, borderRadius: 1.8, bgcolor: '#eef0ff', color: '#626ed1', display: 'grid', placeItems: 'center' }}><GraphicEqRounded sx={{ fontSize: 17 }} /></Box><Box><Typography sx={{ fontSize: 14, fontWeight: 800 }}>ActivityStream</Typography><Typography variant="caption" color="text.secondary">System Observation Plane</Typography></Box></Stack><Box sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: '#4bc48b', boxShadow: '0 0 0 4px #e8f8f0' }} /></Stack><Divider sx={{ my: 2.4 }} /><Typography sx={{ fontSize: 11, color: '#969eae', fontWeight: 800, letterSpacing: 1, mb: 1.5 }}>EXECUTION EVENTS</Typography><Stack spacing={2.1}>{activities.map((event, index) => <Stack direction="row" spacing={1.2} key={`${event.time}-${index}`}><Box sx={{ width: 27, height: 27, borderRadius: 1.5, bgcolor: index === 0 ? '#eef0ff' : '#f4f5f8', color: index === 0 ? '#626ed1' : '#7d8799', display: 'grid', placeItems: 'center', flexShrink: 0, '& svg': { fontSize: 16 } }}>{event.icon}</Box><Box><Typography sx={{ fontSize: 12.5, lineHeight: 1.45, fontWeight: index === 0 ? 700 : 500 }}>{event.message}</Typography><Typography variant="caption" color="text.secondary">{event.time}</Typography></Box></Stack>)}</Stack><Box sx={{ mt: 4, p: 1.5, borderRadius: 2.5, bgcolor: '#f7f8fc' }}><Stack direction="row" spacing={1} alignItems="flex-start"><SmartToyRounded sx={{ color: '#777fdb', fontSize: 18, mt: .2 }} /><Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.5 }}>只记录系统事件，不承载对话或 Agent thought。</Typography></Stack></Box></Box>
}

function Overview({ emit, proj, onPickUpload, onReference, onSkipMaterial, onAcceptOutline, onRejectOutline, onProposeOutline }: { emit: (message: string, icon?: ReactNode) => void; proj: Projection | null; onPickUpload: (requestId: string) => void; onReference: (requestId: string) => void; onSkipMaterial: (requestId: string) => void; onAcceptOutline: (proposalId: string) => void; onRejectOutline: (proposalId: string) => void; onProposeOutline: () => void }) {
  const fallbackAssets = [
    { title: '素材', status: 'requested', detail: '5 项资产', tone: 'warning' as Tone, icon: <ImageRounded /> },
    { title: '知识', status: 'ready', detail: '摘要已提取', tone: 'success' as Tone, icon: <PsychologyRounded /> },
    { title: '大纲', status: 'proposal', detail: '3 个候选', tone: 'warning' as Tone, icon: <DescriptionRounded /> },
    { title: '脚本', status: 'generating', detail: '预计 2 分钟', tone: 'info' as Tone, icon: <EditNoteRounded /> },
    { title: '场景', status: 'draft', detail: '等待开始', tone: 'neutral' as Tone, icon: <VideoCameraBackRounded /> },
  ]
  const fallbackRequests: MaterialRequestView[] = [{
    request_id: 'mr_demo', asset_id: 'demo',
    target: { artifact_id: 'script', step_id: 'n_003' },
    type: 'visual_reference', description: 'Claude Code 设置页面截图',
    status: 'open', annotation: '',
  }]
  const requests = proj && proj.material_requests.length ? proj.material_requests : fallbackRequests
  const creationProposals = (proj?.pending_proposals ?? []).filter((p) => p.type === 'creation' && p.target?.artifact_id === 'outline')
  const assetCards = proj && proj.assets.length
    ? assetCardsDef.map(([aid, title, icon]) => {
        const a = proj.assets.find(x => x.artifact_id === aid)
        if (!a) return null
        const tone: Tone = a.stale ? 'warning' : a.status === 'approved' ? 'purple' : 'neutral'
        return { title, status: a.stale ? 'stale' : a.status, detail: `v${a.version}`, tone, icon }
      }).filter((x): x is NonNullable<typeof x> => x !== null)
    : fallbackAssets
  return <Box><SectionHeading eyebrow="Project pulse · 01" title="创作状态地图" detail="项目上下文中的事项入口，不表示固定流水线。" action={<Button variant="outlined" onClick={() => emit('项目设置已打开', <TaskAltRounded />)} sx={{ borderColor: '#e0e3ec', color: '#5c6477' }}>项目设置</Button>} /><Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.4} sx={{ overflowX: { sm: 'auto' }, pb: 1 }}>{assetCards.map(({ title, status, detail, tone, icon }) => <Card key={title} variant="outlined" sx={{ minWidth: 150, flex: 1, borderColor: '#e6e9f1', borderRadius: 3, bgcolor: 'rgba(255,255,255,.82)' }}><CardContent sx={{ p: 2.1, '&:last-child': { pb: 2.1 } }}><Box sx={{ color: toneStyles[tone].color }}>{icon}</Box><Typography sx={{ fontWeight: 800, mt: 1.4, fontSize: 14 }}>{title}</Typography><Typography sx={{ color: toneStyles[tone].color, fontSize: 12, fontWeight: 700, mt: .55 }}>{status}</Typography><Typography variant="caption" color="text.secondary">{detail}</Typography>{title === '脚本' && <LinearProgress variant="determinate" value={80} sx={{ mt: 1, height: 5, borderRadius: 4 }} />}{title === '脚本' && proj?.quality && <Typography sx={{ fontSize: 11, fontWeight: 700, mt: 1, color: proj.quality.warning_count > 0 ? '#b56b11' : '#16845b' }}>{proj.quality.warning_count > 0 ? `⚠ ${proj.quality.warning_count} warnings` : 'Quality checked'}</Typography>}</CardContent></Card>)}</Stack><Paper variant="outlined" sx={{ mt: 2, p: 2, borderRadius: 3, bgcolor: 'rgba(255,255,255,.7)' }}><Stack direction="row" spacing={1.2} alignItems="center"><PsychologyRounded sx={{ color: '#8b5cf6' }} /><Box><Typography sx={{ fontWeight: 800 }}>知识摘要</Typography><Typography variant="body2" color="text.secondary">已从项目素材提取 3 个主题：权限模式、安全边界、工具调用确认。</Typography></Box></Stack></Paper><Divider sx={{ my: 4 }} /><SectionHeading eyebrow="Your decisions · 02" title="待处理事项" detail="确认动作会形成对应 Workflow 意图。" /><Stack spacing={1.8}>{requests.map((request) => <MaterialRequestCard key={request.request_id} request={request} onUpload={() => onPickUpload(request.request_id)} onReference={() => onReference(request.request_id)} onSkip={() => onSkipMaterial(request.request_id)} />)}{creationProposals.length === 0 && proj && proj.assets.some((a) => a.artifact_id === 'knowledge') && <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3, bgcolor: 'rgba(255,255,255,.7)' }}><Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} justifyContent="space-between" alignItems={{ sm: 'center' }}><Box><Typography sx={{ fontWeight: 800 }}>大纲候选</Typography><Typography variant="caption" color="text.secondary">基于知识摘要生成 3 版大纲提案（Creation Proposal）</Typography></Box><Button size="small" variant="contained" startIcon={<DescriptionRounded />} onClick={onProposeOutline} sx={{ bgcolor: '#626ed1' }}>生成大纲候选</Button></Stack></Paper>}{creationProposals.map((proposal) => <ProposalCard key={proposal.proposal_id} proposal={proposal} onAccept={() => onAcceptOutline(proposal.proposal_id)} onReject={() => onRejectOutline(proposal.proposal_id)} />)}</Stack><Divider sx={{ my: 4 }} /><SectionHeading eyebrow="Decision History · 03" title="决策记录" detail="C-035 provenance ledger——解释每个已接受决策的来源（可查可收回）。" /><Stack spacing={1.2}>{proj?.review_queue?.decision_history.length ? proj.review_queue.decision_history.map((d) => <Paper key={d.id} variant="outlined" sx={{ px: 2, py: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontSize: 12.5, fontWeight: 700 }}>{d.proposal}<Box component="span" sx={{ ml: 1.5, fontWeight: 400, color: '#8a91a0' }}>{d.action}</Box></Typography><Typography variant="caption" color="text.secondary">来源：{d.origin === 'human' ? '人工确认' : d.origin === 'system_default' ? '系统默认' : d.origin} · {new Date(d.ts * 1000).toLocaleTimeString()}</Typography></Box></Stack></Paper>) : <Typography variant="body2" color="text.secondary">暂无已接受决策记录。</Typography>}</Stack></Box>
}

function App() {
  const [view, setView] = useState<View>('overview'); const [selected, setSelected] = useState('001'); const [project, setProject] = useState('Claude Code 权限模式教程')
  const [projectAnchor, setProjectAnchor] = useState<HTMLElement | null>(null); const [createOpen, setCreateOpen] = useState(false); const [projectName, setProjectName] = useState('')
  const [projects, setProjects] = useState<{ name: string; workspace_path: string }[]>([])
  const [revisionStep, setRevisionStep] = useState<string | null>(null); const [intent, setIntent] = useState(''); const [revisionPreview, setRevisionPreview] = useState(false); const [confirm, setConfirm] = useState<'material' | 'approve' | 'reference' | null>(null)
  const [refNote, setRefNote] = useState(''); const [uploadTarget, setUploadTarget] = useState<{ requestId: string; file: File } | null>(null); const [referenceTarget, setReferenceTarget] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [activities, setActivities] = useState<Event[]>([{ message: '脚本 Step 001 已生成', icon: <CheckCircleRounded />, time: '刚刚' }, { message: 'ProposalCreated · 等待确认', icon: <DescriptionRounded />, time: '2 分钟前' }, { message: 'MaterialRequested · 1 项', icon: <AddPhotoAlternateRounded />, time: '5 分钟前' }, { message: 'ValidationCompleted · 知识摘要', icon: <PsychologyRounded />, time: '12 分钟前' }, { message: 'ErrorOccurred · 预览素材缺失', icon: <ErrorOutlineRounded />, time: '18 分钟前' }])
  const [proj, setProj] = useState<Projection | null>(null)
  const [live, setLive] = useState(false)
  const [proposal, setProposal] = useState<{ proposal_id: string; impact_set?: string[]; payload?: { old_value: string; new_value: string } | null; validation?: RevisionValidation } | null>(null)
  const [srtText, setSrtText] = useState(''); const [srtOpen, setSrtOpen] = useState(false)
  const [voiceOpen, setVoiceOpen] = useState(false); const [voiceCands, setVoiceCands] = useState<Candidate[]>([])
  const [visualOpen, setVisualOpen] = useState(false); const [visualCands, setVisualCands] = useState<Candidate[]>([])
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
  useEffect(() => { loadState() }, [loadState])
  useEffect(() => {
    if (!live) return
    const es = new EventSource(`${BACKEND}/api/events`)
    es.onmessage = () => loadState()  // SSE 事件驱动投影刷新
    return () => es.close()
  }, [live, loadState])
  const stepCards: StepCardData[] = proj && proj.steps.length
    ? proj.steps.map(s => ({
        id: s.id,
        type: s.intent === 'show_impl' ? 'Code' : s.intent === 'show_relation' ? 'Flow' : 'Explain',
        duration: `${s.duration_sec}s`,
        status: proj.stale_view.includes('script') ? 'stale' : s.status,
        tone: (proj.stale_view.includes('script') ? 'warning' : s.status === 'approved' ? 'purple' : 'neutral') as Tone,
        copy: s.narration,
        icon: <MenuBookRounded />,
      }))
    : steps
  const pendingRevisionSteps = new Set((proj?.pending_proposals ?? []).filter((p) => p.type === 'revision').map((p) => p.target?.step_id))
  const streamEvents: Event[] = proj && proj.events.length
    ? proj.events.slice(-6).reverse().map(e => ({
        message: `${e.type}${e.payload?.tool ? ` · ${e.payload.tool}` : ''}`,
        icon: eventIcon[e.type] ?? <TaskAltRounded />,
        time: '实时',
      }))
    : activities
  const emit = (message: string, icon: ReactNode = <TaskAltRounded />) => setActivities((current) => [{ message, icon, time: '刚刚' }, ...current].slice(0, 6))
  const openRevision = (id: string) => { setRevisionStep(id); setRevisionPreview(false); setIntent(''); setProposal(null) }
  const submitRevision = async () => {
    if (!intent.trim() || revisionStep === null) return
    // A-007：意图 → 候选生成（LLM 只产候选，不落盘）→ propose（Proposal 承载 candidate/validation）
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
  }
  const confirmRevision = async () => {
    if (proposal?.proposal_id) {
      await callTool('apply_revision', { proposal_id: proposal.proposal_id, confirmed: true })
      setProposal(null)
    } else {
      emit(`Revision ProposalCreated · Step ${revisionStep}`, <EditNoteRounded />)
    }
    setRevisionStep(null); setRevisionPreview(false); setIntent('')
  }
  const pendingRequestRef = useRef('')
  const materialAction = async (requestId: string, action: 'skip') => {
    const r = await callTool('resolve_material_request', { request_id: requestId, action, note: '占位符渲染', confirmed: true })
    if (r?.ok) emit(`MaterialRequest · ${requestId} skipped`, <ChevronRightRounded />)
    else emit(`MaterialRequest 失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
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
      if (j.status) emit(`MaterialRequest · 已上传 ${uploadTarget.file.name}`, <AddPhotoAlternateRounded />)
      else emit(`上传失败：${j.error ?? '未知错误'}`, <ErrorOutlineRounded />)
      loadState()
    } catch { emit('后端不可达：上传失败', <ErrorOutlineRounded />) }
    setUploadTarget(null)
  }
  const onReference = (requestId: string) => { setReferenceTarget(requestId); setRefNote(''); setConfirm('reference') }
  const confirmReference = async () => {
    if (!referenceTarget) return
    const r = await callTool('resolve_material_request', { request_id: referenceTarget, action: 'reference', note: refNote.trim(), confirmed: true })
    if (r?.ok) emit('MaterialRequest · 示意已记录', <AutoAwesomeRounded />)
    else emit(`提供示意失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    setConfirm(null); setReferenceTarget(null)
  }
  const confirmApprove = async () => {
    const r = await callTool('approve_step', { step_id: selected, confirmed: true })
    if (r?.ok) emit(`Approval Confirmation · Step ${selected} approved`, <CheckCircleRounded />)
    else emit(`批准失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
    setConfirm(null)
  }
  const acceptOutline = async (proposalId: string) => {
    const creation = (proj?.pending_proposals ?? []).filter((p) => p.type === 'creation' && p.target?.artifact_id === 'outline')
    const idx = creation.findIndex((p) => p.proposal_id === proposalId)
    if (idx < 0) return
    const r = await callTool('select_outline', { version_index: idx, confirmed: true })
    if (r?.ok) emit(`Outline Proposal accepted · v${r.version}`, <CheckCircleRounded />)
    else emit(`接受失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const rejectOutline = async (proposalId: string) => {
    const r = await callTool('reject_proposal', { proposal_id: proposalId, confirmed: true })
    if (r?.ok) emit('Outline Proposal rejected', <CloseRounded />)
    else emit(`拒绝失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const proposeOutline = async () => {
    const r = await callTool('propose_outline', {})
    if (r?.ok) emit('Outline proposals created · 3 版', <DescriptionRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const selectedAudio = (proj?.audio_segments ?? []).find((s) => s.step_id === selected)
  const generateVoice = async () => {
    const r = await callTool('generate_audio', { step_id: selected })
    if (r?.ok) emit(`Audio generated · ${r.artifact_id} v${r.version}`, <GraphicEqRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const selectedSubtitle = (proj?.subtitle_segments ?? []).find((s) => s.step_id === selected)
  const generateSubtitle = async () => {
    const r = await callTool('generate_subtitle', { step_id: selected })
    if (r?.ok) emit(`Subtitle generated · ${r.artifact_id} v${r.version}`, <SubtitlesRounded />)
    else emit(`生成失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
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
    const r = await callTool('propose_voice_identity', {})
    if (r?.need_user_confirm) { setVoiceCands(r.candidates ?? []); setVoiceOpen(true) }
    else emit(`声音候选失败：${r?.error ?? '后端不可达'}`, <ErrorOutlineRounded />)
  }
  const confirmVoice = async (c: Candidate) => {
    const r = await callTool('accept_voice_identity', { proposal_id: 'cr_voice_identity', voice_id: c.voice_id, confirmed: true })
    if (r?.ok) emit(`Voice Identity accepted · ${c.persona}`, <GraphicEqRounded />)
    else emit(`确认失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setVoiceOpen(false)
  }
  const chooseVisual = async () => {
    const r = await callTool('propose_visual_direction', {})
    if (r?.need_user_confirm) { setVisualCands(r.candidates ?? []); setVisualOpen(true) }
    else emit(`视觉候选失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
  }
  const confirmVisual = async (c: Candidate) => {
    const r = await callTool('accept_visual_direction', { proposal_id: 'cr_visual_direction', style: c.style, confirmed: true })
    if (r?.ok) emit(`Visual Direction accepted · ${c.style}`, <VisibilityRounded />)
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
    if (r?.ok) { setProject(name); emit(`SessionResumed · ${name}`, <DescriptionRounded />) }
    else emit(`切换项目失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setProjectAnchor(null)
  }
  const createProject = async () => {
    if (!projectName.trim()) return
    const r = await callTool('create_project', { project_name: projectName.trim() })
    if (r?.ok) { setProject(r.project_name); emit(`ProjectCreated · ${r.project_name}`, <TaskAltRounded />); loadProjects() }
    else emit(`创建失败：${r?.error ?? '未知错误'}`, <ErrorOutlineRounded />)
    setCreateOpen(false); setProjectName('')
  }
  return <Box sx={{ minHeight: '100vh', bgcolor: '#f8f9fc', color: '#242938' }}><Box component="header" sx={{ height: 66, px: { xs: 2, md: 4 }, display: 'flex', alignItems: 'center', justifyContent: 'space-between', bgcolor: 'rgba(255,255,255,.86)', borderBottom: '1px solid #e9ebf2', backdropFilter: 'blur(16px)', position: 'sticky', top: 0, zIndex: 5 }}><Stack direction="row" spacing={{ xs: 1.5, md: 4 }} alignItems="center"><Stack direction="row" spacing={1.1} alignItems="center"><Box sx={{ width: 29, height: 29, borderRadius: 2, bgcolor: '#6366f1', color: 'white', display: 'grid', placeItems: 'center' }}><PlayArrowRounded sx={{ fontSize: 18 }} /></Box><Typography sx={{ fontWeight: 900, letterSpacing: -.5, fontSize: { xs: 14, md: 16 } }}>CodeNarrator</Typography></Stack><Divider orientation="vertical" flexItem sx={{ display: { xs: 'none', md: 'block' }, height: 27 }} /><Button endIcon={<ArrowDropDownRounded />} onClick={(event) => setProjectAnchor(event.currentTarget)} sx={{ color: '#555e72', fontWeight: 700, textTransform: 'none', minWidth: 0, maxWidth: { xs: 170, md: 'none' }, overflow: 'hidden', whiteSpace: 'nowrap' }}>{project}</Button><Menu anchorEl={projectAnchor} open={Boolean(projectAnchor)} onClose={() => setProjectAnchor(null)}>{projects.map((p) => <MenuItem key={p.workspace_path} onClick={() => switchProject(p.workspace_path, p.name)}>{p.name}</MenuItem>)}<Divider sx={{ my: .5 }} /><MenuItem onClick={() => { setProjectAnchor(null); setCreateOpen(true) }}><strong>＋</strong>&nbsp; 新建项目</MenuItem></Menu></Stack><Stack direction="row" spacing={1.2} alignItems="center"><IconButton size="small" onClick={() => emit('Notification 查看已打开', <NotificationsNoneRounded />)} sx={{ color: '#82899a' }}><NotificationsNoneRounded /></IconButton><Avatar sx={{ width: 32, height: 32, bgcolor: '#252a3c', fontSize: 12, fontWeight: 800 }}>L</Avatar></Stack></Box><Box sx={{ px: { xs: 2, md: 4 }, pt: 2.3, pb: 4 }}><Tabs value={view} onChange={(_, value: View) => setView(value)} sx={{ minHeight: 42, '& .MuiTabs-indicator': { height: 3, borderRadius: 3, bgcolor: '#6366f1' }, '& .MuiTab-root': { minHeight: 42, px: { xs: 1.2, md: 2 }, mr: { xs: .3, md: 1 }, color: '#8a91a0', fontWeight: 700, textTransform: 'none', fontSize: 13 }, '& .Mui-selected': { color: '#4e5ac3 !important' } }}><Tab value="overview" icon={<LayersRounded sx={{ fontSize: 18 }} />} iconPosition="start" label="Overview" /><Tab value="review" icon={<EditNoteRounded sx={{ fontSize: 18 }} />} iconPosition="start" label="Step Review" /><Tab value="scene" icon={<VideoCameraBackRounded sx={{ fontSize: 18 }} />} iconPosition="start" label="Scene Preview" /></Tabs><Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(0, 1fr) 282px' }, maxWidth: 1520, mx: 'auto', mt: 2.2, border: '1px solid #e7e9f0', borderRadius: 4, overflow: 'hidden', bgcolor: 'rgba(255,255,255,.48)', minHeight: 680 }}><Box sx={{ p: { xs: 2.2, md: 3.5 }, minWidth: 0 }}>{view === 'overview' && <Overview emit={emit} proj={proj} onPickUpload={onPickUpload} onReference={onReference} onSkipMaterial={(id) => materialAction(id, 'skip')} onAcceptOutline={acceptOutline} onRejectOutline={rejectOutline} onProposeOutline={proposeOutline} />}{view === 'review' && <Box><SectionHeading eyebrow="Content review · 02" title="Step Review" detail="审阅器：只读查看 narration、visual intent 与 duration。" action={<Chip label="无直接编辑" sx={{ bgcolor: '#f3f5f8', color: '#6b7280' }} />} /><Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(300px,.9fr) minmax(380px,1.1fr)' }, gap: 2.2 }}><Stack spacing={1.4} sx={{ maxHeight: { lg: 'calc(100vh - 235px)' }, overflowY: { lg: 'auto' }, pr: { lg: 1 }, '&::-webkit-scrollbar': { width: 6 }, '&::-webkit-scrollbar-thumb': { bgcolor: '#d5d8e3', borderRadius: 3 } }}>{stepCards.map((step) => <Box key={step.id}><StepCard step={step} selected={selected === step.id} onSelect={() => setSelected(step.id)} onRevision={() => openRevision(step.id)} onApprove={() => { setSelected(step.id); setConfirm('approve') }} pending={pendingRevisionSteps.has(step.id)} /></Box>)}</Stack><Paper variant="outlined" sx={{ p: { xs: 1.5, md: 2.2 }, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)', height: 'fit-content' }}><Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}><Box><Typography sx={{ fontWeight: 800 }}>Preview Canvas</Typography><Typography variant="caption" color="text.secondary">当前选中 Step {selected} · 只读观察</Typography></Box><Tooltip title="M1 禁止画面直接操作"><VisibilityRounded sx={{ color: '#7e8799' }} /></Tooltip></Stack><PreviewCanvas step={selected} compact /><Alert icon={<WarningAmberRounded fontSize="small" />} severity="warning" sx={{ mt: 2, borderRadius: 2.5 }}>Step 003 有 stale / rewrite_requested 投影，需确认重写。</Alert></Paper></Box></Box>}{view === 'scene' && <Box><SectionHeading eyebrow="Observation mode · 03" title="Scene Preview" detail="单步画面观察；无 Timeline、无场景编辑。" action={<Chip icon={<VisibilityRounded />} label="只读观察" sx={{ bgcolor: '#eef0ff', color: '#5965c7', fontWeight: 700 }} />} /><Paper variant="outlined" sx={{ p: { xs: 1.5, md: 3.5 }, borderRadius: 4, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}><Box sx={{ maxWidth: 850, mx: 'auto' }}><Stack direction="row" spacing={1} sx={{ mb: 1.5 }}><Typography variant="body2" color="text.secondary">选择单步：</Typography>{steps.map((step) => <Button key={step.id} size="small" variant={selected === step.id ? 'contained' : 'outlined'} onClick={() => setSelected(step.id)} sx={{ minWidth: 54, bgcolor: selected === step.id ? '#626ed1' : undefined }}>Step {step.id}</Button>)}</Stack><PreviewCanvas step={selected} /><Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" spacing={1} sx={{ mt: 2.5 }}><Box><Typography sx={{ fontWeight: 800 }}>Scene · 关联 Step {selected}</Typography><Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>当前渲染版本 v1.2 · AI 示意模式</Typography></Box><Stack direction="row" spacing={1} alignItems="center"><StatusChip label="ready" tone="success" /><Button size="small" startIcon={<EditNoteRounded />} onClick={() => openRevision(selected)} sx={{ color: '#626ed1' }}>Request Revision</Button></Stack></Stack><Divider sx={{ my: 2.5 }} /><Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }}><Box sx={{ width: 38, height: 38, borderRadius: 2, bgcolor: '#fff0f0', color: '#d35661', display: 'grid', placeItems: 'center' }}><ErrorOutlineRounded /></Box><Box sx={{ flex: 1 }}><Typography sx={{ fontSize: 13, fontWeight: 700 }}>缺少架构图 · AssetRequirement</Typography><Typography variant="caption" color="text.secondary">该素材需要处理，场景当前仍显示占位符。</Typography></Box><Button size="small" variant="outlined" onClick={() => setView('overview')} sx={{ borderColor: '#dfe2f0', color: '#626ed1' }}>前往 Overview 处理</Button></Stack><Divider sx={{ my: 2.5 }} /><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 800 }}>Voice Identity</Typography>{proj?.voice_identity ? <Typography variant="caption" color="text.secondary">{proj.voice_identity.identity.persona} · {proj.voice_identity.identity.voice_id}{Object.keys(proj.voice_identity.expressions).length > 0 && ` · ${Object.keys(proj.voice_identity.expressions).length} 处情绪覆盖`}</Typography> : <Typography variant="caption" color="text.secondary">尚未选择声音身份——Human 决策（M3 Demo Moment）</Typography>}</Box><Button size="small" variant="outlined" startIcon={<GraphicEqRounded />} onClick={chooseVoice} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Choose Voice</Button></Stack><Divider sx={{ my: 2.5 }} /><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 800 }}>Visual Direction</Typography>{proj?.visual_direction ? <Typography variant="caption" color="text.secondary">{proj.visual_direction.style} · {proj.visual_direction.desc}</Typography> : <Typography variant="caption" color="text.secondary">尚未选择视觉方向——依赖 confirmed Scene（C-036 锚点）</Typography>}</Box><Button size="small" variant="outlined" startIcon={<VisibilityRounded />} onClick={chooseVisual} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Choose Style</Button></Stack><Divider sx={{ my: 2.5 }} /><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 800 }}>Voice · Step {selected}</Typography>{selectedAudio ? <Typography variant="caption" color="text.secondary">Expected {selectedAudio.expected}s / Actual {selectedAudio.actual}s · {selectedAudio.voice_id}</Typography> : <Typography variant="caption" color="text.secondary">尚未生成声音——Generate Voice 生成 TTS 音频（Storyboard → Media 第一条生产链）</Typography>}</Box><Button size="small" variant="contained" startIcon={<GraphicEqRounded />} onClick={generateVoice} sx={{ bgcolor: '#626ed1' }}>Generate Voice</Button></Stack>{selectedAudio && <Box sx={{ mt: 1.5, borderRadius: 2.5, bgcolor: '#f4f6fb', p: 1.5 }}><audio controls src={`${BACKEND}/api/media/${selectedAudio.path}`} style={{ width: '100%' }} /></Box>}<Divider sx={{ my: 2.5 }} /><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 800 }}>Subtitle · Step {selected}</Typography>{selectedSubtitle ? <Typography variant="caption" color="text.secondary">字幕已生成 · {selectedSubtitle.segment_count} 段 · {fmtSec(selectedSubtitle.start)}–{fmtSec(selectedSubtitle.end)} · {selectedSubtitle.format.toUpperCase()}</Typography> : <Typography variant="caption" color="text.secondary">尚未生成字幕——Generate Subtitle 从音频边界派生（SentenceBoundary 唯一时间源，纯格式转换）</Typography>}</Box><Stack direction="row" spacing={1}>{selectedSubtitle && <Button size="small" variant="outlined" startIcon={<VisibilityRounded />} onClick={viewSrt} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>View SRT</Button>}<Button size="small" variant="contained" startIcon={<SubtitlesRounded />} onClick={generateSubtitle} sx={{ bgcolor: '#626ed1' }}>Generate Subtitle</Button></Stack></Stack></Box></Paper></Box>}</Box><ActivityStream activities={streamEvents} /></Box></Box><Dialog open={revisionStep !== null && !revisionPreview} onClose={() => setRevisionStep(null)} fullWidth maxWidth="sm"><DialogTitle sx={{ fontWeight: 800 }}>Revision Request · Step {revisionStep}</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>输入修改意图与约束；这不是内容编辑框。</Typography><TextField autoFocus fullWidth multiline minRows={4} placeholder="例如：更口语化，并压缩到 6 秒。" value={intent} onChange={(event) => setIntent(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setRevisionStep(null)}>取消</Button><Button variant="contained" startIcon={<SendRounded />} onClick={submitRevision} disabled={!intent.trim()} sx={{ bgcolor: '#626ed1' }}>生成候选并查看影响</Button></DialogActions></Dialog><Dialog open={revisionStep !== null && revisionPreview} onClose={() => setRevisionStep(null)} fullWidth maxWidth="sm"><DialogTitle sx={{ fontWeight: 800 }}>Change Preview · Step {revisionStep}</DialogTitle><DialogContent><ChangePreviewPanel stepId={revisionStep ?? ''} onCancel={() => setRevisionStep(null)} onConfirm={confirmRevision} onRegenerate={submitRevision} payload={proposal?.payload} validation={proposal?.validation} impact={proposal?.impact_set?.map(i => `${i.charAt(0).toUpperCase()}${i.slice(1)} · ${impactLabels[i] ?? i}`) ?? impactSet} /></DialogContent></Dialog><input ref={fileInputRef} type="file" style={{ display: 'none' }} onChange={onFileChosen} /><Dialog open={confirm === 'material'} onClose={() => setConfirm(null)}><DialogTitle>确认上传 human 素材</DialogTitle><DialogContent><Typography color="text.secondary">{uploadTarget ? `上传 ${uploadTarget.file.name} → workspace/assets/，请求转 resolved。` : '上传动作需要确认。'}</Typography></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={uploadFile} sx={{ bgcolor: '#626ed1' }}>确认上传</Button></DialogActions></Dialog><Dialog open={confirm === 'reference'} onClose={() => setConfirm(null)} fullWidth maxWidth="sm"><DialogTitle>提供示意（Reference）</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>补充描述 / URL / 示例说明——这是人类补充信息，不创建素材资产（P1 契约）。</Typography><TextField autoFocus fullWidth multiline minRows={3} placeholder="例如：类似工业机械臂结构图，参考 https://…" value={refNote} onChange={(event) => setRefNote(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={confirmReference} disabled={!refNote.trim()} sx={{ bgcolor: '#626ed1' }}>记录示意</Button></DialogActions></Dialog><Dialog open={confirm === 'approve'} onClose={() => setConfirm(null)}><DialogTitle>确认批准 Step {selected}</DialogTitle><DialogContent><Typography color="text.secondary">确认操作将提交 Approval Confirmation（step 状态转移 draft → approved，不产生新版本）；已确认步若被波及，会显示待确认重写。</Typography></DialogContent><DialogActions><Button onClick={() => setConfirm(null)}>取消</Button><Button variant="contained" onClick={confirmApprove} sx={{ bgcolor: '#626ed1' }}>确认批准</Button></DialogActions></Dialog><Dialog open={createOpen} onClose={() => setCreateOpen(false)}><DialogTitle>新建项目</DialogTitle><DialogContent><Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>输入项目名称——Bootstrap 将经 ProjectService 初始化 workspace 骨架（Runtime 初始化，非向导）。</Typography><TextField autoFocus fullWidth label="项目名称" value={projectName} onChange={(event) => setProjectName(event.target.value)} /></DialogContent><DialogActions><Button onClick={() => setCreateOpen(false)}>取消</Button><Button variant="contained" onClick={createProject} disabled={!projectName.trim()} sx={{ bgcolor: '#626ed1' }}>创建项目</Button></DialogActions></Dialog><Dialog open={srtOpen} onClose={() => setSrtOpen(false)} fullWidth maxWidth="sm"><DialogTitle>SRT · Step {selected}<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>只读查看 · 无字幕编辑（M4 范围）</Box></DialogTitle><DialogContent><Box component="pre" sx={{ fontFamily: 'Consolas, monospace', fontSize: 12.5, bgcolor: '#f4f6fb', borderRadius: 2, p: 2, m: 0, whiteSpace: 'pre-wrap', maxHeight: 380, overflowY: 'auto' }}>{srtText}</Box></DialogContent><DialogActions><Button onClick={() => setSrtOpen(false)}>关闭</Button></DialogActions></Dialog><Dialog open={voiceOpen} onClose={() => setVoiceOpen(false)} fullWidth maxWidth="sm"><DialogTitle>Voice Identity · 选择声音身份<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>创作决策 · Human 选择</Box></DialogTitle><DialogContent><Stack spacing={1.2}>{voiceCands.map((c) => <Paper key={c.voice_id} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>{c.persona}</Typography><Typography variant="caption" color="text.secondary">{c.voice_id} · {c.desc}</Typography></Box><Button size="small" variant="contained" onClick={() => confirmVoice(c)} sx={{ bgcolor: '#626ed1' }}>采用</Button></Stack></Paper>)}</Stack></DialogContent></Dialog><Dialog open={visualOpen} onClose={() => setVisualOpen(false)} fullWidth maxWidth="sm"><DialogTitle>Visual Direction · 选择视觉方向<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>依赖 confirmed Scene（C-036）</Box></DialogTitle><DialogContent><Stack spacing={1.2}>{visualCands.map((c) => <Paper key={c.style} variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography sx={{ fontWeight: 700, fontSize: 13.5 }}>{c.style}</Typography><Typography variant="caption" color="text.secondary">{c.desc}</Typography></Box><Button size="small" variant="contained" onClick={() => confirmVisual(c)} sx={{ bgcolor: '#626ed1' }}>采用</Button></Stack></Paper>)}</Stack></DialogContent></Dialog></Box>
}
export default App
