/** GUI Refactor Step 5：ProductionView（制作交付）——Runtime Control Area。
 * Owns：Pipeline 状态与控制 / 试听与字幕（折叠）/ Quality 观察 / Final Output。
 * Forbidden：Modify Narrative / 编辑 timeline（不经修改管理直接改）。 */

import { Box, Collapse, Paper, Typography } from '@mui/material'
import { HelpOutlineRounded, CheckRounded, WarningAmberRounded } from '@mui/icons-material'
import { useState } from 'react'
import { useProductionRuntime } from '../../hooks/useProductionRuntime'
import { SectionHeading } from '../../components/common/SectionHeading'
import { Stack } from '../../components/common/Stack'
import { PipelineStatus } from './PipelineStatus'
import { AudioReview } from './AudioReview'
import { SubtitlePreview } from './SubtitlePreview'
import { QualitySummary } from './QualitySummary'
import { FinalOutput } from './FinalOutput'
import { useWorkspace } from '../../app/WorkspaceContext'

function ProductionStateView({ rt }: { rt: ReturnType<typeof useProductionRuntime> }) {
  const { runtimeStatus } = rt
  const [open, setOpen] = useState(false)
  if (!runtimeStatus) return null
  const fin = runtimeStatus.artifacts.find((a) => a.type === 'final_artifact')
  const staleChain = runtimeStatus.artifacts.filter((a) => a.state === 'stale')
  const artLabel = (aid: string) => ({ audio_manifest: '配音', timeline: '时间线', render_execution: '章节渲染', final_artifact: '出片', scene: '场景' })[aid] ?? aid
  const stateLabel = (s: string) => ({ current: '当前', stale: '过期', missing: '缺失', unknown: '未知' })[s] ?? s
  return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Box component="button" role="button" tabIndex={0} onClick={() => setOpen((v) => !v)} sx={{ display: 'flex', alignItems: 'center', gap: 1, width: '100%', bgcolor: 'transparent', border: 'none', cursor: 'pointer', p: 0, textAlign: 'left' }}>
      <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>生产状态（治理视图 · 依赖链）</Typography>
      <Typography variant="caption" color="text.secondary">{open ? '（收起）' : '（展开）'}</Typography>
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>只读投影（M7-01）——AI 解释走 Assistant。</Typography>
    <Collapse in={open}>
      <Box sx={{ mt: 1.2 }}>
        {fin && <Typography variant="body2" sx={{ fontSize: 12.5, color: fin.state === 'current' ? '#16845b' : fin.state === 'stale' ? '#b56b11' : '#8a91a0', mb: 1 }}>
          最终视频：{fin.state === 'current' ? '当前' : fin.state === 'stale' ? `过期 — ${artLabel(fin.stale_reason?.source ?? '')} ${fin.stale_reason?.source_version} 已更新（需要：${staleChain.filter((a) => a.type !== 'final_artifact').map((a) => artLabel(a.type)).join(' · ') || '章节渲染 · 合成'}）` : stateLabel(fin.state)} · {fin.version}
        </Typography>}
        <Stack spacing={.6}>
          {runtimeStatus.artifacts.map((a) => {
            const icon = a.state === 'current' ? <CheckRounded sx={{ fontSize: 14, color: '#16845b' }} />
              : a.state === 'stale' ? <WarningAmberRounded sx={{ fontSize: 14, color: '#b56b11' }} />
                : <HelpOutlineRounded sx={{ fontSize: 14, color: '#9aa1b1' }} />
            return <Stack key={a.type} direction="row" spacing={1.2} alignItems="center" sx={{ px: 1.4, py: .8, borderRadius: 2, bgcolor: '#fafbfe', border: '1px solid #e9ebf2' }}>
              <Box sx={{ display: 'grid', placeItems: 'center', width: 22 }}>{icon}</Box>
              <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', width: 170 }}>{artLabel(a.type)}</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>{a.state === 'current' ? '当前' : a.state === 'stale' ? `过期 — ${artLabel(a.stale_reason?.source ?? '')} ${a.stale_reason?.source_version} 已更新` : stateLabel(a.state)}</Typography>
              {a.version && <Typography variant="caption" color="text.secondary">{a.version}</Typography>}
            </Stack>
          })}
        </Stack>
      </Box>
    </Collapse>
  </Paper>
}

export function ProductionView() {
  const rt = useProductionRuntime()
  const { projection: proj } = useWorkspace()

  return <Box>
    <SectionHeading eyebrow="制作交付 · 03" title="制作交付" detail="当前生产状态是什么，如何控制输出？——Runtime 控制场（不编辑内容）" />
    <PipelineStatus rt={rt} />
    <Stack spacing={1.5} sx={{ mt: 1.5 }}>
      <AudioReview chapters={proj?.production?.audio?.chapters} open={rt.audioOpen} onToggle={() => rt.setAudioOpen((v) => !v)} />
      <SubtitlePreview timeline={proj?.timeline ?? { exists: false, version: 0, tracks: [] }} open={rt.subtitleOpen} onToggle={() => rt.setSubtitleOpen((v) => !v)} />
      <FinalOutput rt={rt} />
      <QualitySummary rt={rt} />
      <ProductionStateView rt={rt} />
    </Stack>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>制作交付消费 Timeline Version——不创造 Narrative Decision；内容变更走修改管理。</Typography>
  </Box>
}
