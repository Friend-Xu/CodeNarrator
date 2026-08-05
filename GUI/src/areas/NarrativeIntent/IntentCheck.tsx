/** GUI Refactor Step 7：IntentCheck——意图与产出的规则冲突（仅规则检查，不评分）。
 * 无冲突 → 折叠为一行通过；有冲突 → 列出 + 重新生成候选（只更新 Story Blueprint
 * candidate + consistency，不触发 Timeline regenerate / Production）。 */

import { Box, Button, CircularProgress, Paper, Typography } from '@mui/material'
import { CheckCircleRounded, WarningAmberRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { Stack } from '../../components/common/Stack'

export function IntentCheck({ onRegenerate }: { onRegenerate: () => void }) {
  const { projection: proj, busy } = useWorkspace()
  const conflicts = proj?.consistency ?? []

  if (conflicts.length === 0) {
    return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
      <Stack direction="row" spacing={1} alignItems="center">
        <CheckCircleRounded sx={{ color: '#16845b', fontSize: 18 }} />
        <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Intent Check</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ ml: 1 }}>无冲突——生成与创作意图一致。</Typography>
      </Stack>
    </Paper>
  }

  return <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#f0d9a6', bgcolor: 'rgba(255,250,240,.9)' }}>
    <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Intent Check</Typography>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.2 }}>意图与产出的规则冲突——仅规则检查，不评分。</Typography>
    <Stack spacing={1}>
      {conflicts.map((f, i) => <Paper key={i} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#f7dfac', bgcolor: '#fffaf0' }}>
        <Stack direction="row" spacing={.8} alignItems="center" sx={{ flexWrap: 'wrap' }}>
          <WarningAmberRounded sx={{ fontSize: 15, color: '#b56b11' }} />
          <Typography sx={{ fontSize: 12.5, fontWeight: 800, color: '#8a5a10' }}>{f.rule}</Typography>
          <Typography variant="caption" color="text.secondary">{f.node_id}</Typography>
        </Stack>
        <Typography variant="body2" sx={{ fontSize: 12.5, color: '#5c5240', mt: .3 }}>{f.message}</Typography>
      </Paper>)}
    </Stack>
    <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 1.4 }}>
      <Button size="small" variant="outlined" startIcon={busy === 'preset' ? <CircularProgress size={13} /> : <WarningAmberRounded sx={{ fontSize: 15 }} />} onClick={onRegenerate} disabled={busy !== null} sx={{ flexShrink: 0, borderColor: '#e0c98f', color: '#8a5a10' }}>{busy === 'preset' ? '重跑中…' : '重新生成候选'}</Button>
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .8 }}>重新生成只更新 Story Blueprint 候选与一致性结果——不触碰 Timeline 与生产。</Typography>
  </Paper>
}
