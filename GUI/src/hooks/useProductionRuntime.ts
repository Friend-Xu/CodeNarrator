/** GUI Refactor Step 5：useProductionRuntime——制作交付数据派生 + 动作薄壳。
 * 边界冻结：Runtime Observation（不修改 Script/Timeline/Scene/Mutation）；
 * Produce/Regenerate 语义区分（Interaction Spec §2.3）。 */

import { useMemo, useState } from 'react'
import { useWorkspace } from '../app/WorkspaceContext'
import type { ProductionStage } from '../types'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

export const PROD_STAGES: { key: 'audio' | 'timeline' | 'render' | 'final'; label: string }[] = [
  { key: 'audio', label: '配音' },
  { key: 'timeline', label: '时间线' },
  { key: 'render', label: '章节渲染' },
  { key: 'final', label: '出片' },
]

export function useProductionRuntime() {
  const { projection: proj, runtimeStatus, refreshWorkspace, setBusy, setNotice } = useWorkspace()
  const [previewOpen, setPreviewOpen] = useState(false)
  const [audioOpen, setAudioOpen] = useState(false)
  const [subtitleOpen, setSubtitleOpen] = useState(false)

  // 四阶段状态派生（只读投影）
  const stages = useMemo(() => {
    if (!proj?.exists) return null
    return PROD_STAGES.map((s) => {
      const st: ProductionStage = proj.production[s.key]
      const state: 'done' | 'stale' | 'partial' | 'missing' =
        s.key === 'audio' && st.status === 'partial' ? 'partial'
          : st.done ? (st.stale ? 'stale' : 'done')
            : 'missing'
      return { key: s.key, label: s.label, state, version: st.version }
    })
  }, [proj?.exists, proj?.production])

  const audioPartial = proj?.production?.audio?.status === 'partial'
    ? { completed: proj.production.audio.completed_chapters ?? 0, expected: proj.production.audio.expected_chapters ?? 0, failed: proj.production.audio.failed_chapters ?? [] }
    : null

  // Produce vs Regenerate：首次制作（timeline 未 done）→ 开始制作；有版本 → 基于当前版本重新制作
  const produceLabel = proj?.production?.timeline?.done ? '基于当前版本重新制作' : '开始制作'

  const fin = proj?.production?.final
  const finalReady = !!(fin && fin.done && !fin.stale && fin.content?.output)
  const finalOut = fin?.content?.output
  const missingFirst = stages?.find((s) => s.state === 'missing')

  // ── 动作薄壳（只发既有端点，不触碰其他 Area）──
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
    setBusy(null); refreshWorkspace()
  }

  const composeFinal = async () => {
    setBusy('compose')
    try {
      const r = await fetch(`${BACKEND}/api/script/compose`, { method: 'POST' })
      const j = await r.json()
      if (j.exists) setNotice('最终视频已生成。')
      else setNotice(j.error ?? '合成失败')
    } catch { setNotice('后端不可达：合成失败') }
    setBusy(null); refreshWorkspace()
  }

  const collectQuality = async () => {
    setBusy('quality')
    try {
      const r = await fetch(`${BACKEND}/api/script/quality/collect`, { method: 'POST' })
      const j = await r.json()
      if (!j.exists) setNotice(j.error ?? '质量采集失败')
    } catch { setNotice('后端不可达：质量采集失败') }
    setBusy(null); refreshWorkspace()
  }

  const openFinalFolder = async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/open-folder`, { method: 'POST' })
      const j = await r.json()
      if (!j.ok) setNotice(j.error ?? '打开文件夹失败')
    } catch { setNotice('后端不可达：打开文件夹失败') }
  }

  return {
    stages,
    audioPartial,
    produceLabel,
    finalReady,
    finalOut,
    finalInfo: fin,
    missingFirst,
    runtimeStatus,
    previewOpen,
    setPreviewOpen,
    audioOpen,
    setAudioOpen,
    subtitleOpen,
    setSubtitleOpen,
    produceVideo,
    composeFinal,
    collectQuality,
    openFinalFolder,
  }
}
