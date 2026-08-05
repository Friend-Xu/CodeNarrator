/** GUI Refactor Step 2.4：Area Placeholder（迁移过渡占位——Step 3+ 逐个迁移真实内容）。
 * 显示职责边界（Owns / Forbidden）与迁移状态，不承载业务。 */

import { Box, Paper, Typography } from '@mui/material'
import { ConstructionRounded } from '@mui/icons-material'
import { Stack } from '../components/common/Stack'

export function AreaPlaceholder({ title, en, owns, forbidden, migrating }: {
  title: string
  en: string
  owns: string[]
  forbidden: string[]
  migrating?: string
}) {
  return <Box>
    <Typography variant="caption" sx={{ color: '#6973c9', fontWeight: 800, letterSpacing: 1.3, fontSize: 11, textTransform: 'uppercase' }}>{en} · Workspace Area</Typography>
    <Typography variant="h5" sx={{ mt: .45, fontWeight: 800, letterSpacing: -.6, color: '#242938', mb: 2 }}>{title}</Typography>
    <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1.5 }}>
        <Box sx={{ width: 36, height: 36, borderRadius: 2, bgcolor: '#eef0ff', color: '#626ed1', display: 'grid', placeItems: 'center' }}><ConstructionRounded /></Box>
        <Box>
          <Typography sx={{ fontWeight: 800 }}>迁移过渡期占位</Typography>
          <Typography variant="caption" color="text.secondary">架构契约已冻结；真实内容随 Step 迁移进入本 Area。</Typography>
        </Box>
      </Stack>
      {migrating && <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>计划迁移：{migrating}</Typography>}
      <Typography sx={{ fontWeight: 800, fontSize: 13, mt: 1.5 }}>Owns（职责）</Typography>
      <Stack spacing={.6} sx={{ mt: .6 }}>{owns.map((o) => <Typography key={o} variant="body2" sx={{ fontSize: 12.5, color: '#4d5468' }}>· {o}</Typography>)}</Stack>
      <Typography sx={{ fontWeight: 800, fontSize: 13, mt: 1.5 }}>Forbidden（禁止）</Typography>
      <Stack spacing={.6} sx={{ mt: .6 }}>{forbidden.map((f) => <Typography key={f} variant="body2" sx={{ fontSize: 12.5, color: '#a05a5a' }}>✕ {f}</Typography>)}</Stack>
    </Paper>
  </Box>
}
