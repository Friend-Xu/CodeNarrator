/** GUI Refactor Step 6：CorrectionHistory——Applied Corrections（只读）。
 * 冻结：历史不是操作队列——禁止 Undo/Edit/Apply Again。 */

import { Box, Chip, Paper, Typography } from '@mui/material'
import { CheckCircleRounded } from '@mui/icons-material'
import { Stack } from '../../components/common/Stack'

export function CorrectionHistory({ count }: { count: number }) {
  return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Stack direction="row" spacing={1} alignItems="center">
      <CheckCircleRounded sx={{ color: '#16845b', fontSize: 18 }} />
      <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Applied Corrections</Typography>
      <Chip size="small" label={`${count} 个`} sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10.5 }} />
    </Stack>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .6 }}>已应用的修正（timeline 消费链）——历史只读，回滚 = 反向 patch（CLI）。</Typography>
    {count === 0 && <Box sx={{ mt: 1 }}><Typography variant="body2" color="text.secondary">无已应用修正。</Typography></Box>}
  </Paper>
}
