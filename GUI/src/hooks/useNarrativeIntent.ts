/** GUI Refactor Step 7：useNarrativeIntent——Story Blueprint 数据派生 + 动作薄壳。
 * 边界（Step 7 冻结）：只更新创作方向 / 章节结构 / Intent Consistency——
 * 不触碰 Timeline / Scene Accept / Production / Render。 */

import { useEffect, useMemo, useState } from 'react'
import { useWorkspace } from '../app/WorkspaceContext'
import { SCRIPT_LABELS, plabel } from '../areas/NarrativeIntent/presetLabels'
import type { ScriptPreset } from '../types'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

export type IntentDiffRow = { field: string; label: string; from: string; to: string }

export function useNarrativeIntent() {
  const { projection: proj, refreshWorkspace, setBusy, setNotice, emitActivity } = useWorkspace()
  const [presets, setPresets] = useState<ScriptPreset[]>([])
  const [changeOpen, setChangeOpen] = useState(false)
  const [candidate, setCandidate] = useState<ScriptPreset | null>(null)

  // 预设列表挂载即加载（更换预设共用）
  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(`${BACKEND}/api/script/presets`)
        if (r.ok) setPresets((await r.json()).presets)
      } catch { /* 后端不可达 */ }
    })()
  }, [])

  const openChange = async () => {
    try {
      const r = await fetch(`${BACKEND}/api/script/presets`)
      if (r.ok) { setPresets((await r.json()).presets); setChangeOpen(true); setCandidate(null) }
      else setNotice('后端不可达：预设列表加载失败')
    } catch { setNotice('后端不可达：预设列表加载失败') }
  }

  // Intent Diff：当前预设 vs 候选预设（字段差投影，非第二事实源）
  const diffRows = useMemo<IntentDiffRow[]>(() => {
    if (!proj?.preset || !candidate) return []
    const rows: IntentDiffRow[] = []
    const pairs: [keyof ScriptPreset, string][] = [
      ['narrative_direction', '口播'], ['visual_direction', '视觉'], ['rendering_defaults', '渲染'],
    ]
    for (const [group, label] of pairs) {
      const a = proj.preset[group] as Record<string, string | boolean>
      const b = candidate[group] as Record<string, string | boolean>
      for (const f of Object.keys(a)) {
        // 只投影已知标签字段（防御：候选含未知 key 时不显示 undefined）
        if (!(f in SCRIPT_LABELS)) continue
        if (String(a[f]) !== String(b[f])) rows.push({ field: f, label, from: plabel(f, a[f]), to: plabel(f, b[f]) })
      }
    }
    return rows
  }, [proj?.preset, candidate])

  const applyPreset = async (presetId: string, label: string) => {
    setBusy('preset')
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace/preset`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preset_id: presetId }),
      })
      const j = await r.json()
      if (j.exists) {
        setChangeOpen(false); setCandidate(null)
        setNotice(`${label} 已应用——脚本候选已重新生成`)
        emitActivity(`${label} 已应用——Story Blueprint 候选已重新生成`, undefined, 'primary')
        refreshWorkspace()  // 响应即投影——创作方向与一致性检查更新
      } else setNotice(j.error ?? '换预设失败')
    } catch { setNotice('后端不可达：换预设失败') }
    setBusy(null)
  }

  // Intent Check 冲突的重新生成：只重跑当前预设（Story Blueprint candidate + consistency 更新）
  const regenerateCandidates = () => {
    if (!proj?.preset?.preset_id) return
    applyPreset(proj.preset.preset_id, '重新生成')
  }

  return {
    presets, changeOpen, setChangeOpen, candidate, setCandidate,
    diffRows, openChange, applyPreset, regenerateCandidates,
  }
}
