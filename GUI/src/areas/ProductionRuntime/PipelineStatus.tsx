/** GUI Refactor Step 5：PipelineStatus——四阶段状态 + Produce/Regenerate 语义。
 * 冻结：状态来自投影（无本地 useState progress）；Produce=首次，Regenerate=版本重建。 */

import { Box, Button, Chip, CircularProgress, Paper, Typography } from '@mui/material'
import { PlayArrowRounded, WarningAmberRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { Stack } from '../../components/common/Stack'
import type { useProductionRuntime } from '../../hooks/useProductionRuntime'

export function PipelineStatus({ rt }: { rt: ReturnType<typeof useProductionRuntime> }) {
  const { busy } = useWorkspace()
  const { stages, audioPartial, produceLabel, produceVideo } = rt
  if (!stages) return null

  const toneOf = (state: string) => {
    if (state === 'partial') return { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', label: '部分完成 ⚠' }
    if (state === 'done') return { color: '#16845b', bg: '#eaf8f1', ring: '#cceedd', label: '已完成' }
    if (state === 'stale') return { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', label: '需重做' }
    return { color: '#9aa1b1', bg: '#f3f5f8', ring: '#e3e7ee', label: '未完成' }
  }

  return <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1.5} sx={{ mb: 1.2, flexWrap: 'wrap' }}>
      <Box>
        <Typography sx={{ fontWeight: 800 }}>Production Pipeline</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>配音 → 时间线 → 渲染 → 出片——状态来自产物版本（只读投影）。</Typography>
      </Box>
      <Button size="small" variant="contained" startIcon={busy === 'genChain' ? <CircularProgress size={13} color="inherit" /> : <PlayArrowRounded />} onClick={produceVideo} disabled={busy !== null} sx={{ bgcolor: '#626ed1', flexShrink: 0 }}>{busy === 'genChain' ? '生产中…' : produceLabel}</Button>
    </Stack>
    <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
      {stages.map((s) => {
        const t = toneOf(s.state)
        return <Chip key={s.key} size="small" label={`${s.label} · ${t.label}${s.state === 'done' ? ` v${s.version}` : ''}`} sx={{ bgcolor: t.bg, color: t.color, border: `1px solid ${t.ring}`, fontWeight: 700, fontSize: 11 }} />
      })}
    </Stack>
    {audioPartial && (
      <Stack direction="row" spacing={1.2} alignItems="center" sx={{ mt: 1.2, p: 1.4, borderRadius: 2, bgcolor: '#fff7e8', border: '1px solid #f7dfac' }}>
        <WarningAmberRounded sx={{ color: '#b56b11', fontSize: 18 }} />
        <Typography variant="body2" sx={{ fontSize: 12.5, color: '#7a4d0e', flex: 1 }}>
          {audioPartial.completed}/{audioPartial.expected} 章节已完成
          {audioPartial.failed.length > 0 && <> · 失败章节: {audioPartial.failed.join(', ')}</>}
        </Typography>
        <Button size="small" variant="outlined" onClick={produceVideo} disabled={busy !== null} sx={{ borderColor: '#e5c28a', color: '#8a5a10', minWidth: 88 }}>
          {busy === 'genChain' ? `Retrying ${audioPartial.failed[0] ?? '…'}` : '重试'}
        </Button>
      </Stack>
    )}
  </Paper>
}
