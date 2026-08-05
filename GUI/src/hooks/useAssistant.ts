/** GUI Refactor Step 8B-1：useAssistant——Assistant 常驻面板数据 + 动作薄壳。
 * 边界冻结（8B-1）：Assistant 只发起意图与解释——不执行任何业务动作
 * （禁 approveModification / produceVideo / applyPreset / runPlan 执行）。
 * 动作结果 → SystemContextDrawer 展示；决策 → emitIntent → navigateArea 进入
 * 对应 Area 由人工完成。 */

import { useCallback, useMemo, useState } from 'react'
import { useWorkspace } from '../app/WorkspaceContext'
import { buildSystemContextViewModel } from '../lib/systemContext'
import type { ChatMsg, ExplanationView, ImpactReportView, RegenerationPlanView } from '../types'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

// 8B-2：AssistantIntent 最终冻结（A-041 契约）——Assistant 唯一产出是意图，
// 不产出业务命令。以后新增 Assistant 能力必须经过此类型；禁止 assistant.execute(action)。
export type AssistantIntent =
  | { type: 'mutation_request'; payload: { text: string } }
  | { type: 'explain_context'; payload: { subjectId: string } }
  | { type: 'navigate_review'; payload: { area: 'mutation' | 'production'; focus?: string } }

export function useAssistant() {
  const { projection: proj, busy, setBusy, setNotice, emitActivity, navigateArea } = useWorkspace()
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [chatInput, setChatInput] = useState('')
  // SystemContextDrawer 数据（解释性视图；动作不在此执行）
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [drawerTab, setDrawerTab] = useState<'why' | 'impact' | 'pending' | 'recovery'>('why')
  const [explanation, setExplanation] = useState<ExplanationView | null>(null)
  const [impactReport, setImpactReport] = useState<ImpactReportView | null>(null)
  const [planReport, setPlanReport] = useState<RegenerationPlanView | null>(null)

  // Why? ——生产事实解释（只解释；展示在 SystemContextDrawer 非 chat bubble）
  const runExplanation = async (subject = 'final_artifact') => {
    setBusy('explain')
    try {
      const r = await fetch(`${BACKEND}/api/agent/explain`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ subject }),
      })
      const j = await r.json()
      if (j.explanation_version) {
        setExplanation(j)
        setDrawerTab('why')
        setDrawerOpen(true)
        emitActivity(`Explanation · ${j.subject.artifact} v${j.subject.version}`, undefined, 'secondary')
      } else setNotice(j.error ?? '解释失败')
    } catch { setNotice('后端不可达：解释失败') }
    setBusy(null)
  }

  // What changes? ——影响分析（解释性投影；不决定生产动作）
  const runImpact = async () => {
    setBusy('impact')
    try {
      const r = await fetch(`${BACKEND}/api/script/production/impact/analyze`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source_artifact: { type: 'timeline', ref: 'timeline' } }),
      })
      const j = await r.json()
      if (j.report_id) {
        setImpactReport(j)
        setDrawerTab('impact')
        setDrawerOpen(true)
        emitActivity(`Impact ${j.report_id} · ${j.affected.length} affected`, undefined, 'secondary')
      } else setNotice(j.error ?? '影响分析失败')
    } catch { setNotice('后端不可达：影响分析失败') }
    setBusy(null)
  }

  // What changes? 入口——绑定 pending_modifications 摘要（禁 Approve/Reject/Apply）
  const openChanges = () => {
    setDrawerTab('pending')
    setDrawerOpen(true)
  }

  // Proceed? ——读取最近 Regeneration Plan（只展示；不执行/不批准/不修改）
  const openProceed = async () => {
    setDrawerTab('recovery')
    setDrawerOpen(true)
    try {
      const ir = await fetch(`${BACKEND}/api/script/production/impact`)
      const reports = (await ir.json()).reports
      if (!reports?.length) { setNotice('暂无影响报告——先执行 What changes? 分析影响。'); return }
      const ref = reports[reports.length - 1].report_id
      const r = await fetch(`${BACKEND}/api/script/production/plan`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ impact_report_ref: ref, source_change: { artifact: 'timeline' } }),
      })
      const j = await r.json()
      if (j.plan_id) { setPlanReport(j); emitActivity(`Plan ${j.plan_id} · ${j.steps.length} 步`, undefined, 'secondary') }
      else setNotice(j.error ?? '计划生成失败')
    } catch { setNotice('后端不可达：计划生成失败') }
  }

  // Chat——conversation 响应渲染；action 按钮只导航（Assistant 不执行）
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
      if (j.response_version) {
        setChat((c) => [...c, { role: 'assistant', content: j.content, resp: j }])
        // 8B-1 Case 1：修改意图响应即路由——Assistant → navigateArea(mutation)（不是 Dialog）
        if (j.type === 'modification_request') emitIntent({ type: 'mutation_request', payload: { text: msg } })
      }
      else setChat((c) => [...c, { role: 'assistant', content: j.error ?? '请求失败' }])
    } catch { setChat((c) => [...c, { role: 'assistant', content: '后端不可达' }]) }
    setBusy(null)
  }

  // intent → navigateArea / openDrawer（C-076：Assistant 只发意图；决策在 Area 内人工完成）
  const emitIntent = useCallback((intent: AssistantIntent) => {
    if (intent.type === 'mutation_request') {
      navigateArea('mutation', { reason: 'assistant_context', focus: 'proposal' })
    } else if (intent.type === 'navigate_review') {
      navigateArea(intent.payload.area, { reason: 'assistant_context' })
    } else {
      setDrawerTab('why'); setDrawerOpen(true)
    }
  }, [navigateArea])

  // 8C：Context Adapter——Backend Projection → SystemContextViewModel（Drawer 只吃 ViewModel）
  const viewModel = useMemo(() => buildSystemContextViewModel({
    explanation,
    impactReport,
    planReport,
    pendingScenes: proj?.pending_scene_proposals ?? [],
    pendingMods: proj?.pending_modifications ?? [],
    pendingCorrs: proj?.corrections?.pending ?? [],
  }), [explanation, impactReport, planReport, proj])

  return {
    busy, chat, chatInput, setChatInput, sendMessage,
    drawerOpen, setDrawerOpen, drawerTab, setDrawerTab,
    viewModel,
    runExplanation, runImpact, openChanges, openProceed, emitIntent,
  }
}
