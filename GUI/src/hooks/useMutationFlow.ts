/** GUI Refactor Step 6：useMutationFlow——Mutation 数据派生 + 动作薄壳。
 * 边界冻结：Proposal before mutation（无直接修改）；批准后停留上下文
 * （全局状态条承载进度）；数据源 = workspace projection（禁止 Area 私有数据源）。 */

import { useMemo, useState } from 'react'
import { useWorkspace } from '../app/WorkspaceContext'
import type { ModificationProposalView, PendingModificationView, CorrectionView } from '../types'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

export type ProposedItem = {
  kind: 'mutation' | 'correction'
  id: string
  summary: string
  source: 'assistant' | 'user' | 'quality'
  impactText: string
}

const correctionSummary = (c: CorrectionView) => {
  const types: Record<string, string> = {
    subtitle_shift: '字幕偏移', scene_duration_adjustment: '场景时长调整', audio_boundary_alignment: '边界对齐',
  }
  return `${types[c.patch_type] ?? c.patch_type} · ${c.target.item_ref}（${c.delta_sec > 0 ? '+' : ''}${c.delta_sec}s）`
}

export function useMutationFlow() {
  const { projection: proj, refreshWorkspace, setBusy, setNotice, emitActivity } = useWorkspace()
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ModificationProposalView | null>(null)
  const [requestOpen, setRequestOpen] = useState(false)
  const [requestIntent, setRequestIntent] = useState('')

  // ── 双子域（统一 Flow 不统一生命周期；全部来自 projection）──
  const proposedChanges: ProposedItem[] = useMemo(() => {
    if (!proj?.exists) return []
    const mutations: ProposedItem[] = (proj.pending_modifications ?? []).map((m: PendingModificationView) => ({
      kind: 'mutation', id: m.id, summary: m.summary, source: m.source,
      impactText: m.target.timeline_version ? `timeline → ${m.target.timeline_version}` : 'timeline 待定',
    }))
    const corrections: ProposedItem[] = (proj.corrections?.pending ?? []).map((c: CorrectionView) => ({
      kind: 'correction', id: c.proposal_id, summary: correctionSummary(c), source: 'quality',
      impactText: `${fmt(c.before.start)}–${fmt(c.before.end)} → ${fmt(c.after.start)}–${fmt(c.after.end)}`,
    }))
    return [...mutations, ...corrections]
  }, [proj?.exists, proj?.pending_modifications, proj?.corrections?.pending])

  const appliedCount = proj?.corrections?.applied?.length ?? 0

  // ── Detail：mutation 按需加载（GET full proposal）；correction 用投影完整数据 ──
  const loadDetail = async (item: ProposedItem) => {
    setSelectedId(item.id)
    if (item.kind === 'correction') {
      const c = (proj?.corrections?.pending ?? []).find((x) => x.proposal_id === item.id)
      setDetail(c ? { proposal_id: c.proposal_id, status: 'proposed', target: { level: 'timeline', ref: c.target.item_ref, label: c.target.track }, change_intent: correctionSummary(c), operation: c.patch_type, reason: '时间事实修正（M5）', candidate: { before: `${fmt(c.before.start)}–${fmt(c.before.end)}`, after: `${fmt(c.after.start)}–${fmt(c.after.end)}`, delta: `${c.delta_sec > 0 ? '+' : ''}${c.delta_sec}s` }, expected_impact: { scenes: [], timeline_sec: [], voice_regeneration: false, artifacts_stale: ['timeline'] } } : null)
      return
    }
    setDetail(null)
    try {
      const r = await fetch(`${BACKEND}/api/script/modification/${item.id}`)
      const j = await r.json()
      if (j.ok) setDetail(j.proposal)
      else setNotice(j.error ?? '提案加载失败')
    } catch { setNotice('后端不可达：提案加载失败') }
  }

  // ── 动作：Approve/Reject（批准后停留——不跳转，全局状态条承载进度）──
  const decide = async (item: ProposedItem, approve: boolean) => {
    setBusy(approve ? 'modApprove' : 'modReject')
    try {
      const url = item.kind === 'mutation'
        ? `${BACKEND}/api/script/modification/${item.id}/${approve ? 'approve' : 'reject'}`
        : `${BACKEND}/api/script/correction/${approve ? 'confirm' : 'reject'}`
      const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ proposal_id: item.id }) })
      const j = await r.json()
      if (j.exists || j.modification_reject || j.ok) {
        setNotice(approve
          ? (item.kind === 'mutation' ? `修改已批准——script v${j.modification_accept?.version ?? '?'}，正在重新生成…` : '修正已应用——Timeline vN+1')
          : '已拒绝（不产生任何变更）')
        emitActivity(approve ? `修改已批准——正在重新生成…` : `提案已拒绝 · ${item.id}`, undefined, 'primary')
        setSelectedId(null); setDetail(null)
        refreshWorkspace()  // 响应即投影——列表消失 + 版本更新
      } else setNotice(j.error ?? (approve ? '批准失败' : '拒绝失败'))
    } catch { setNotice('后端不可达') }
    setBusy(null)
  }

  // ── 新建 Mutation Request（意图 → Proposal；页面内，非 Dialog）──
  const createRequest = async () => {
    const intent = requestIntent.trim()
    if (!intent) return
    setBusy('modPropose')
    try {
      const r = await fetch(`${BACKEND}/api/script/modification/propose`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ intent }),
      })
      const j = await r.json()
      if (j.ok) {
        setNotice('Mutation Proposal 已创建——确认后应用')
        emitActivity(`Mutation Proposal 已创建：${j.proposal.proposal_id}`, undefined, 'primary')
        setRequestIntent(''); setRequestOpen(false)
        refreshWorkspace()
      } else if (j.unresolved) setNotice('未定位到修改目标——请指定修改范围，例如：第 3 章 / Scene 12 / "Agent Boundary"')
      else setNotice(j.error ?? 'Change Proposal 生成失败')
    } catch { setNotice('后端不可达：Change Proposal 失败') }
    setBusy(null)
  }

  return {
    proposedChanges,
    appliedCount,
    selectedId,
    detail,
    requestOpen,
    setRequestOpen,
    requestIntent,
    setRequestIntent,
    loadDetail,
    decide,
    createRequest,
  }
}

const fmt = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}.${Math.round((s % 1) * 10)}`
