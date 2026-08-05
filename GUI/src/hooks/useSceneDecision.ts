/** GUI Refactor Step 4：useSceneDecision——Scene 决策数据派生 + 动作薄壳。
 * 边界（Step 4 冻结）：Accept 只改变 Scene Decision 状态（不启动 Production）；
 * 不提供 Timeline 编辑；数据全部来自现有 /api/script/* 端点。 */

import { useMemo, useState } from 'react'
import { useWorkspace } from '../app/WorkspaceContext'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

export type SceneStep = {
  step_id: string
  title: string
  type: string
  scene: { confirmed: boolean; type: string; purpose: string } | null
}

export function useSceneDecision() {
  const { projection: proj, refreshWorkspace, setBusy, setNotice, emitActivity } = useWorkspace()
  const [selectedStepId, setSelectedStepId] = useState<string | null>(null)
  const [chapterFilter, setChapterFilter] = useState<string>('all')
  const [statusFilter, setStatusFilter] = useState<string>('all')

  // 章节 → 步骤（分组数据，来自 scene_plan 投影）
  const chapters = useMemo(() => (proj?.scene_plan?.chapters ?? []).map((ch) => ({
    chapter_id: ch.chapter_id,
    theme: ch.theme,
    steps: ch.steps as SceneStep[],
  })), [proj?.scene_plan])

  // pending 提案（proposal_id → step_id 映射）
  const pendingByStep = useMemo(() => {
    const m = new Map<string, { proposal_id: string }>()
    for (const p of proj?.pending_scene_proposals ?? []) {
      if (p.step_id) m.set(p.step_id, { proposal_id: p.proposal_id })
    }
    return m
  }, [proj?.pending_scene_proposals])

  const allSteps = useMemo(() => chapters.flatMap((ch) => ch.steps), [chapters])

  // 筛选后的列表（章节分组 + 状态筛选）
  const filteredChapters = useMemo(() => chapters
    .filter((ch) => chapterFilter === 'all' || ch.chapter_id === chapterFilter)
    .map((ch) => ({
      ...ch,
      steps: ch.steps.filter((s) => {
        if (statusFilter === 'all') return true
        if (statusFilter === 'pending') return pendingByStep.has(s.step_id)
        if (statusFilter === 'confirmed') return !!s.scene?.confirmed
        return false
      }),
    }))
    .filter((ch) => ch.steps.length > 0), [chapters, chapterFilter, statusFilter, pendingByStep])

  const selectedStep = allSteps.find((s) => s.step_id === selectedStepId) ?? null
  const selectedPending = selectedStep ? pendingByStep.get(selectedStep.step_id) ?? null : null

  // 该 step 所属章节的音频（生产链生成后，章节级试听）
  const selectedChapterAudio = useMemo(() => {
    if (!selectedStep) return null
    const chapter = chapters.find((ch) => ch.steps.some((s) => s.step_id === selectedStep.step_id))
    if (!chapter) return null
    return (proj?.production?.audio?.chapters ?? []).find((c) => c.chapter_id === chapter.chapter_id) ?? null
  }, [selectedStep, chapters, proj?.production?.audio?.chapters])

  const allDone = !!proj?.checkpoint && ['normalize', 'plan_axes', 'compile_storyboard'].every((s) => proj.checkpoint?.stages[s] === 'done')

  const generateProposals = async () => {
    setBusy('sceneProp')
    try {
      const r = await fetch(`${BACKEND}/api/script/scenes/propose`, { method: 'POST' })
      const j = await r.json()
      if (j.scene_handoff) {
        setNotice(`Scene Proposals 已创建：${j.scene_handoff.created.length} 个待确认（${j.scene_handoff.skipped.length} 个已确认）`)
        emitActivity(`Scene Proposals 已创建：${j.scene_handoff.created.length} 个待确认（${j.scene_handoff.skipped.length} 个已确认）`, undefined, 'primary')
        refreshWorkspace()  // 响应即投影——pending 立即列出
      } else setNotice(j.error ?? 'Scene Proposal 失败')
    } catch { setNotice('后端不可达：Scene Proposal 失败') }
    setBusy(null)
  }

  const acceptProposal = async (proposalId: string, stepId: string) => {
    setBusy('sceneAcc')
    try {
      const r = await fetch(`${BACKEND}/api/script/scenes/${proposalId}/accept`, { method: 'POST' })
      const j = await r.json()
      if (j.scene_accept) {
        setNotice(`${stepId} 已确认（scene 资产 v${j.scene_accept.version}）——可运行生产链`)
        emitActivity(`Scene ${stepId} 已确认（scene 资产 v${j.scene_accept.version}）`, undefined, 'primary')
        refreshWorkspace()  // 响应即投影——列表项消失 + 场景卡已确认
      } else setNotice(j.error ?? '确认失败')
    } catch { setNotice('后端不可达：确认失败') }
    setBusy(null)
  }

  return {
    chapters: filteredChapters,
    allSteps,
    pendingByStep,
    selectedStep,
    selectedPending,
    selectedChapterAudio,
    selectedStepId,
    setSelectedStepId,
    chapterFilter,
    setChapterFilter,
    statusFilter,
    setStatusFilter,
    allDone,
    generateProposals,
    acceptProposal,
  }
}
