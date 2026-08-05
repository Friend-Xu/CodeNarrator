/** GUI Refactor Step 3：usePendingActions——Pending Actions 三件套派生。
 * Derived User Attention Model（非 Source of Truth）——只从 projection 派生，
 * 不产生任何状态。routing 目标按 IA §5：scene → 场景管理；mutation/correction
 * → 修改管理。 */

import type { AreaId } from '../app/WorkspaceContext'
import type { ScriptProj } from '../types'

export type PendingActionItem = {
  kind: 'scene' | 'mutation' | 'correction'
  area: AreaId
  label: string
  count: number
}

export function usePendingActions(proj: ScriptProj | null): PendingActionItem[] {
  if (!proj?.exists) return []
  const items: PendingActionItem[] = []
  const sceneCount = (proj.pending_scene_proposals ?? []).length
  const mutCount = (proj.pending_modifications ?? []).length
  const corrCount = (proj.corrections?.pending ?? []).length
  if (sceneCount > 0) items.push({ kind: 'scene', area: 'scene', label: '场景等待确认', count: sceneCount })
  if (mutCount > 0) items.push({ kind: 'mutation', area: 'mutation', label: '修改提案待批准', count: mutCount })
  if (corrCount > 0) items.push({ kind: 'correction', area: 'mutation', label: '时间修正待确认', count: corrCount })
  return items
}
