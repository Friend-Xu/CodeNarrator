/** GUI Refactor Step 2：Area Availability 派生（Interaction Spec §4.2）。
 * 数据全部来自现有 /api/script/workspace 投影——禁止 UI 专用后端。
 * 优先级：attention > active > available > locked。 */

import type { AreaId } from '../app/WorkspaceContext'
import type { ScriptProj } from '../types'

export type Availability = 'attention' | 'active' | 'available' | 'locked'

const CHECKPOINT_STAGES = ['normalize', 'plan_axes', 'compile_storyboard']

export function deriveAvailability(proj: ScriptProj | null, currentArea: AreaId): Record<AreaId, Availability> {
  const exists = !!proj?.exists
  const storyReady = exists && CHECKPOINT_STAGES.every((s) => proj!.checkpoint?.stages[s] === 'done')
  const scenesConfirmed = exists && !!proj!.scenes && proj!.scenes!.confirmed === proj!.scenes!.total
  const timelineDone = exists && proj!.production?.timeline?.done
  const hasPendingScene = (proj?.pending_scene_proposals ?? []).length > 0
  const hasPendingMutation = (proj?.pending_modifications ?? []).length > 0
  const hasPendingCorrection = (proj?.corrections?.pending ?? []).length > 0
  const anyPending = hasPendingScene || hasPendingMutation || hasPendingCorrection
  const hasIntentConflict = (proj?.consistency ?? []).length > 0
  // production attention：运行中/partial/final stale（无运行时态投影时以 stale/partial 为准）
  const audioPartial = exists && proj!.production?.audio?.status === 'partial'
  const finalStale = exists && proj!.production?.final?.stale

  const base: Record<AreaId, 'attention' | 'available' | 'locked'> = {
    workbench: exists ? (anyPending ? 'attention' : 'available') : 'available',
    narrative: !exists ? 'locked' : hasIntentConflict ? 'attention' : 'available',
    scene: !storyReady ? 'locked' : hasPendingScene ? 'attention' : 'available',
    mutation: !timelineDone ? 'locked' : (hasPendingMutation || hasPendingCorrection) ? 'attention' : 'available',
    production: !scenesConfirmed ? 'locked' : (audioPartial || finalStale) ? 'attention' : 'available',
  }
  // active 覆盖（当前 Area）；attention 优先于 active
  return { ...base, [currentArea]: base[currentArea] === 'attention' ? 'attention' : 'active' }
}

export const LOCKED_REASONS: Record<AreaId, string> = {
  workbench: '',
  narrative: '尚未创建工作区——先通过顶部「导入」创建项目。',
  scene: '故事蓝图尚未确认——先完成故事蓝图（章节结构生成）。',
  mutation: '尚无时间线资产——先完成制作交付（生产链生成 timeline）。',
  production: '场景尚未全部确认——先在场景管理确认所有场景。',
}
