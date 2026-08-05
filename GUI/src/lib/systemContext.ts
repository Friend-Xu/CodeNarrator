/** GUI Refactor Step 8C：System Context View Model + Context Adapter。
 * 架构：Backend Projection → Context Adapter → SystemContextViewModel → Drawer。
 * Drawer 不直接吃 domain object——防止 SystemContextDrawer 演变成万能 Inspector。
 * 冻结：ViewModel 只解释不执行（无 action/approve/apply 字段——结构性禁止）。 */

import type { ExplanationView, ImpactReportView, RegenerationPlanView } from '../types'

export type EvidenceItem = { source: string; ref: string; detail: string }
export type PendingItem = {
  id: string
  kind: 'scene_proposal' | 'modification' | 'correction'
  summary: string
  source?: string
}

export type SystemContextViewModel = {
  subject: string
  why: { available: boolean; summary: string; evidence: EvidenceItem[]; source: string }
  impact: { available: boolean; artifacts: { name: string; state: 'direct' | 'transitive' }[]; unaffected: string[] }
  pending: { count: number; items: PendingItem[] }
  recovery: { available: boolean; nextSteps: string[]; status: string }
}

export function buildSystemContextViewModel(input: {
  explanation: ExplanationView | null
  impactReport: ImpactReportView | null
  planReport: RegenerationPlanView | null
  pendingScenes: { proposal_id: string }[]
  pendingMods: { id: string; summary: string; source: string }[]
  pendingCorrs: { proposal_id: string; patch_type: string }[]
}): SystemContextViewModel {
  const why = input.explanation
    ? {
        available: true,
        summary: input.explanation.narrative,
        evidence: input.explanation.evidence,
        // version 已带 "v" 前缀（"v2"）——不再拼接
        source: `${input.explanation.subject.artifact} ${input.explanation.subject.version}`,
      }
    : { available: false, summary: '', evidence: [], source: '' }

  const impact = input.impactReport
    ? {
        available: true,
        artifacts: input.impactReport.affected.map((a) => ({ name: `${a.artifact} ${a.version}`, state: a.impact })),
        unaffected: input.impactReport.unaffected.map((a) => `${a.artifact} ${a.version}`),
      }
    : { available: false, artifacts: [], unaffected: [] }

  const pendingItems: PendingItem[] = [
    ...input.pendingScenes.map((s) => ({ id: s.proposal_id, kind: 'scene_proposal' as const, summary: '场景提案待确认' })),
    ...input.pendingMods.map((m) => ({ id: m.id, kind: 'modification' as const, summary: m.summary, source: m.source })),
    ...input.pendingCorrs.map((c) => ({ id: c.proposal_id, kind: 'correction' as const, summary: `时间修正 ${c.patch_type}` })),
  ]

  const recovery = input.planReport
    ? {
        available: true,
        nextSteps: input.planReport.steps.map((s) => `${s.action} → ${s.target}`),
        status: `${input.planReport.plan_id} · ${input.planReport.status} · source ${input.planReport.source.artifact} ${input.planReport.source.version} changed`,
      }
    : { available: false, nextSteps: [], status: '' }

  return {
    subject: input.explanation
      ? `${input.explanation.subject.artifact} ${input.explanation.subject.version}`
      : input.impactReport
        ? `${input.impactReport.source.artifact} ${input.impactReport.source.version}`
        : 'Production Context',
    why,
    impact,
    pending: { count: pendingItems.length, items: pendingItems },
    recovery,
  }
}
