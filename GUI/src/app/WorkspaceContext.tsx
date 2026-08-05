/** GUI Refactor Step 2：WorkspaceContext（共享投影状态 + 导航状态）。
 * 边界冻结（GUI-Refactor-Plan §2.1）：只承载 projection/runtime/ui/actions
 * （refreshWorkspace/emitActivity），禁止业务 command（acceptScene/createMutation/
 * produceVideo/applyPreset——业务 command 属各 Area 内部）。 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { TaskAltRounded } from '@mui/icons-material'
import type { Event, ProductionStateView, ScriptProj } from '../types'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

// ── Router transition contract（GUI-Refactor-Plan §3.1：禁止 setArea 直设）──
export type AreaId = 'workbench' | 'narrative' | 'scene' | 'mutation' | 'production'
export type NavigationIntent = {
  reason: 'user_navigation' | 'pending_action' | 'assistant_context' | 'status_indicator'
  focus?: string
  filter?: string
}

export const AREAS: { id: AreaId; label: string; en: string }[] = [
  { id: 'workbench', label: '项目工作台', en: 'Workbench' },
  { id: 'narrative', label: '故事蓝图', en: 'Narrative Intent' },
  { id: 'scene', label: '场景管理', en: 'Scene Decision' },
  { id: 'mutation', label: '修改管理', en: 'Mutation Handling' },
  { id: 'production', label: '制作交付', en: 'Production Runtime' },
]

type WorkspaceContextValue = {
  projection: ScriptProj | null
  runtimeStatus: ProductionStateView | null
  busy: string | null
  notice: string | null
  activityEvents: Event[]
  currentArea: AreaId
  lastIntent: NavigationIntent | null
  refreshWorkspace: () => Promise<void>
  emitActivity: (message: string, icon?: ReactNode, level?: Event['level']) => void
  setBusy: (b: string | null) => void
  setNotice: (n: string | null) => void
  navigateArea: (area: AreaId, intent?: NavigationIntent) => void
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null)

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [projection, setProjection] = useState<ScriptProj | null>(null)
  const [runtimeStatus, setRuntimeStatus] = useState<ProductionStateView | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [activityEvents, setActivityEvents] = useState<Event[]>([])
  const [currentArea, setCurrentArea] = useState<AreaId>('workbench')
  const [lastIntent, setLastIntent] = useState<NavigationIntent | null>(null)

  const refreshWorkspace = useCallback(async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace`)
      if (r.ok) setProjection(await r.json())
    } catch { /* 后端不可达 */ }
  }, [])
  useEffect(() => {
    refreshWorkspace()
    const t = setInterval(refreshWorkspace, 5000)
    return () => clearInterval(t)
  }, [refreshWorkspace])

  // M7-01：prodState 独立拉取（不塞 workspace 轮询）
  useEffect(() => {
    if (!projection?.exists) return
    (async () => {
      try {
        const r = await fetch(`${BACKEND}/api/script/production/state`)
        if (r.ok) setRuntimeStatus(await r.json())
      } catch { /* 后端不可达 */ }
    })()
  }, [projection?.exists])

  const emitActivity = useCallback((message: string, icon: ReactNode = <TaskAltRounded />, level?: Event['level']) => {
    setActivityEvents((current) => [{ message, icon, time: '刚刚', level }, ...current].slice(0, 6))
  }, [])

  // transition contract：所有 Area 切换必须经 navigateArea（禁止 setArea 直设）
  const navigateArea = useCallback((area: AreaId, intent?: NavigationIntent) => {
    setCurrentArea(area)
    setLastIntent(intent ?? null)
  }, [])

  const value = useMemo(() => ({
    projection, runtimeStatus, busy, notice, activityEvents,
    currentArea, lastIntent,
    refreshWorkspace, emitActivity, setBusy, setNotice, navigateArea,
  }), [projection, runtimeStatus, busy, notice, activityEvents, currentArea, lastIntent, refreshWorkspace, emitActivity, navigateArea])

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext)
  if (!ctx) throw new Error('useWorkspace must be used within WorkspaceProvider')
  return ctx
}
