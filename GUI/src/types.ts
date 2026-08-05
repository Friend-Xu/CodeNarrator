/** GUI Refactor Step 1：公共类型提取（从 App.tsx 迁出，单一来源）。 */

import type { ReactNode } from 'react'

export type Tone = 'success' | 'purple' | 'warning' | 'info' | 'neutral'
// A-041：事件分级（Interaction Spec §4.1）——primary = 用户需要知道
// （展开提示），secondary = 只进历史（Event Log 非 Notification Center）
export type Event = { message: string; icon: ReactNode; time: string; level?: 'primary' | 'secondary' }

export type ScriptPreset = { preset_id: string; preset_version: number; source: string; display: { name: string }; narrative_direction: Record<string, string | boolean>; visual_direction: Record<string, string>; rendering_defaults: Record<string, string>; voice_direction?: { style?: string; speed?: string; emotion?: string } }
export type ProductionStage = {
  done: boolean; version: number; stale: boolean
  // C-085：audio 完整性状态（真实 artifact completeness；枚举冻结）
  status?: 'missing' | 'partial' | 'done'
  completed_chapters?: number
  expected_chapters?: number
  failed_chapters?: string[]
  content?: { timeline_ref?: { artifact: string; version: number }; composition?: { method: string; transition: string }; output?: { artifact: string; format: string }; duration?: number; chapters?: { chapter_id: string; render_ref: string }[] } | null
  chapters?: { chapter_id: string; audio_artifact: string; duration: number }[]
  updated_at?: number | null
}
export type CorrectionView = {
  proposal_id: string
  patch_type: 'subtitle_shift' | 'scene_duration_adjustment' | 'audio_boundary_alignment'
  target: { track: string; item_ref: string }
  delta_sec: number
  before: { start: number; end: number }
  after: { start: number; end: number }
}
export type TimelineView = {
  exists: boolean; version: number
  tracks: { type: string; items: { ref: string; start: number; end: number; text?: string | null }[] }[]
}
export type QualitySignalView = {
  signal_id: string
  signal_type: string
  severity: 'warning' | 'error'
  target: { artifact_type: string; ref: string }
  source_artifact: { type: string; version: number }
  generated_from: { type: string; version: number }[]
  evidence: Record<string, unknown>
}
export type QualityReportView = {
  report_id: string
  report_version: string
  source_snapshot: { signals: { ref: string; version: number }[] }
  summary: { total: number; error: number; warning: number }
  groups: { signal_type: string; signals: string[] }[]
}
export type AssistedProposalView = {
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
export type ProductionStateView = {
  projection_version: string
  workspace: string
  generated_at: string
  artifacts: {
    type: string; ref: string; version: string
    state: 'current' | 'stale' | 'missing' | 'unknown'
    stale_reason: { source: string; source_version: string } | null
  }[]
}
export type ImpactReportView = {
  report_id: string
  impact_report_version: string
  source: { artifact: string; version: string }
  affected: { artifact: string; version: string; impact: 'direct' | 'transitive' }[]
  unaffected: { artifact: string; version: string }[]
}
export type RegenerationPlanView = {
  plan_id: string
  plan_version: string
  source: { artifact: string; version: string }
  impact_report_ref: string
  steps: { order: number; action: string; target: string; reason: string }[]
  status: 'generated' | 'reviewed' | 'dismissed'
}
export type ExplanationView = {
  explanation_version: string
  source_context: Record<string, unknown>
  subject: { artifact: string; version: string }
  cause: string[]
  evidence: { source: string; ref: string; detail: string }[]
  narrative: string
}
export type AgentResponseView = {
  response_version: string
  type: 'explanation' | 'summary' | 'context_view' | 'action_request' | 'modification_request'
  context_ref: Record<string, unknown>
  content: string
  related_refs: { source: string; ref: string; detail?: string }[]
}
export type ChatMsg = { role: 'user' | 'assistant'; content: string; resp?: AgentResponseView }
export type ScriptProj = {
  exists: boolean; workspace_dir: string
  preset: ScriptPreset | null
  generation_context: { input_source?: string; preset?: { id: string; version: number }; default_preset?: boolean } | null
  checkpoint: { pipeline_version?: string; stages: Record<string, string> } | null
  scenes?: { confirmed: number; total: number }
  consistency: { rule: string; node_id: string; message: string }[]
  review: { chapter_id: string; title: string; nodes: { id: string; hook: string; payoff: string; narration_text: string; visual_goal: string; shot_plan: string }[] }[]
  scene_plan: { chapters: { chapter_id: string; theme: string; steps: { step_id: string; title: string; type: string; scene?: { confirmed: boolean; type: string; purpose: string } | null }[] }[] } | null
  pending_scene_proposals: { proposal_id: string; step_id?: string }[]
  // A-041（Step 0）：Mutation Proposal 待确认（attention item；Projection ≠ Domain Object）
  pending_modifications: PendingModificationView[]
  production: { audio: ProductionStage; timeline: ProductionStage; render: ProductionStage; final: ProductionStage }
  corrections: { pending: CorrectionView[]; applied: string[] }
  timeline: TimelineView
  quality: { exists: boolean; report: QualityReportView | null; signals: QualitySignalView[]; proposals: AssistedProposalView[] }
}

// C-083 Modification Loop
export type ModificationProposalView = {
  proposal_id: string; status: string
  target: { level: string; ref: string; label: string }
  change_intent: string; operation: string; reason: string
  candidate: Record<string, string>
  expected_impact: { scenes: string[]; timeline_sec: string[]; voice_regeneration: boolean; artifacts_stale: string[] }
}

// A-041（Step 0）：Pending Actions——pending_modifications attention item
// （Projection ≠ Domain Object；full proposal 由 Mutation Area 按需加载）
export type PendingModificationView = {
  id: string
  type: 'mutation_proposal'
  source: 'assistant' | 'user' | 'quality'
  status: 'pending'
  target: { artifact: string; timeline_version: string }
  summary: string
}
