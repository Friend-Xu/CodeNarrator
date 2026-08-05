/** GUI Refactor Step 1：Workspace Status Bar（从 App.tsx ProgressStrip 提取）。
 * 冻结定位：Workspace State Indicator（非 Job Notification）——stale/outdated
 * 是正常状态，任何时间可见。点击行为（Router 阶段接管）：
 * active runtime → ProductionRuntime；否则 → Workbench focus 对应状态卡。 */

import { Box, Paper, Tooltip, Typography } from '@mui/material'
import type { ProductionProgressSummary } from '../../../progress'

export function WorkspaceStatusBar({ summary }: { summary: ProductionProgressSummary }) {
  const items: { key: string; label: string; value: string; ready: boolean; note: string }[] = [
    { key: 'repository', label: 'Repository', value: summary.repository.ready ? '✓' : '—', ready: summary.repository.ready, note: '项目已被理解（输入源 + 内容提取完成）' },
    { key: 'story', label: 'Story', value: summary.story.ready ? '✓' : '—', ready: summary.story.ready, note: '故事蓝图已进入可生产状态（构建完成）' },
    { key: 'scenes', label: 'Scenes', value: `${summary.scenes.confirmed}/${summary.scenes.total}`, ready: summary.scenes.total > 0 && summary.scenes.confirmed === summary.scenes.total, note: '已确认场景 / 场景总数（Proposal 确认后进入生产链）' },
    { key: 'production', label: 'Production', value: summary.production.version ?? '—', ready: !!summary.production.version, note: '生产链版本（render 优先，timeline fallback）' },
    { key: 'final', label: 'Final', value: summary.final.ready ? '✓' : '—', ready: summary.final.ready, note: '最终产物（final_artifact 资产状态，非文件存在）' },
  ]
  return <Paper variant="outlined" sx={{ p: 1.2, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', mb: 2, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1 }}>
    <Typography variant="caption" sx={{ color: '#8a91a0', fontWeight: 800, mr: .5, fontSize: 11 }}>生产进度</Typography>
    {items.map((it) => (
      <Tooltip key={it.key} title={it.note}>
        <Box onClick={() => document.getElementById(`ws-${it.key}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
          sx={{ px: 1.2, py: .5, borderRadius: 2, cursor: 'pointer', bgcolor: it.ready ? '#eaf8f1' : '#f3f5f8', color: it.ready ? '#16845b' : '#8a91a0', border: `1px solid ${it.ready ? '#cceedd' : '#e3e7ee'}`, display: 'flex', alignItems: 'center', gap: .6, '&:hover': { borderColor: '#8c96ed' } }}>
          <Typography sx={{ fontSize: 12, fontWeight: 800 }}>{it.label}</Typography>
          <Typography sx={{ fontSize: 12, fontWeight: 700 }}>{it.value}</Typography>
        </Box>
      </Tooltip>
    ))}
  </Paper>
}
