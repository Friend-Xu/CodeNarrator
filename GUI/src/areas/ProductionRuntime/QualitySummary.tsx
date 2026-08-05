/** GUI Refactor Step 5：QualitySummary——质量只观察，不修改。
 * 边界冻结（IA §2.5）：Quality Summary = Production Observation；
 * 质量导致的变更属修改管理——[创建修正任务] 只做 Contextual Transition。 */

import { Box, Button, Chip, CircularProgress, Paper, Typography } from '@mui/material'
import { WarningAmberRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { Stack } from '../../components/common/Stack'
import type { useProductionRuntime } from '../../hooks/useProductionRuntime'

export function QualitySummary({ rt }: { rt: ReturnType<typeof useProductionRuntime> }) {
  const { projection: proj, busy, navigateArea } = useWorkspace()
  const { collectQuality } = rt
  if (!proj?.exists) return null

  return <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1} sx={{ mb: 1, flexWrap: 'wrap' }}>
      <Box>
        <Typography sx={{ fontWeight: 800 }}>Quality</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>观察层只读——不修改任何内容；信号详情在「系统内部」。</Typography>
      </Box>
      <Stack direction="row" spacing={1} alignItems="center">
        {proj.quality.exists && proj.quality.report && (proj.quality.report.summary.warning > 0 || proj.quality.report.summary.error > 0) && (
          <Button size="small" variant="outlined" onClick={() => navigateArea('mutation', { reason: 'pending_action', filter: 'pending', focus: 'first' })} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>创建修正任务 →</Button>
        )}
        <Button size="small" variant="outlined" startIcon={busy === 'quality' ? <CircularProgress size={12} color="inherit" /> : <WarningAmberRounded />} onClick={collectQuality} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{busy === 'quality' ? '采集中…' : '采集'}</Button>
      </Stack>
    </Stack>
    {proj.quality.exists && proj.quality.report
      ? <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
          <Chip size="small" label={`Report ${proj.quality.report.report_id} · snapshot`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5 }} />
          {proj.quality.report.summary.error > 0 && <Chip size="small" label={`Errors ${proj.quality.report.summary.error}`} sx={{ bgcolor: '#fdecec', color: '#c05656', fontWeight: 700, fontSize: 10.5 }} />}
          {proj.quality.report.summary.warning > 0 && <Chip size="small" label={`Warnings ${proj.quality.report.summary.warning}`} sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10.5 }} />}
          {proj.quality.report.summary.warning === 0 && proj.quality.report.summary.error === 0 && <Chip size="small" label="无异常" sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10.5 }} />}
        </Stack>
      : <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>未采集——点击「采集」运行检查规则，不改变任何内容。</Typography>}
  </Paper>
}
