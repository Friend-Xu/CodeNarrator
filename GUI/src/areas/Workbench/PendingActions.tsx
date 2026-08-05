/** GUI Refactor Step 3：PendingActions——待办聚合展示 + Attention Routing。
 * Forbidden（Workbench Contract）：不处理 Pending——点击只发 navigateArea
 * （reason=pending_action, filter=pending, focus=first）。 */

import { Button, Paper, Typography } from '@mui/material'
import { CheckRounded, ChevronRightRounded, WarningAmberRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { usePendingActions } from '../../hooks/usePendingActions'
import { Stack } from '../../components/common/Stack'

export function PendingActions() {
  const { projection, navigateArea } = useWorkspace()
  const items = usePendingActions(projection)

  return <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', mb: 2 }}>
    <Typography sx={{ fontWeight: 800 }}>待办（Pending Actions）</Typography>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3, mb: 1.5 }}>只展示与路由——处理在所属 Area。</Typography>
    {items.length === 0
      ? <Stack direction="row" spacing={1} alignItems="center"><CheckRounded sx={{ color: '#16845b', fontSize: 18 }} /><Typography variant="body2" color="text.secondary">无待办——所有决策点已处理。</Typography></Stack>
      : <Stack spacing={1}>
          {items.map((item) => (
            <Stack key={item.kind} direction="row" spacing={1.5} alignItems="center" sx={{ px: 1.6, py: 1.2, borderRadius: 2.5, border: '1px solid #f7dfac', bgcolor: '#fffaf0' }}>
              <WarningAmberRounded sx={{ color: '#b56b11', fontSize: 18 }} />
              <Typography sx={{ fontSize: 13.5, fontWeight: 700, flex: 1 }}>{item.count} 个{item.label}</Typography>
              <Button size="small" endIcon={<ChevronRightRounded />} onClick={() => navigateArea(item.area, { reason: 'pending_action', filter: 'pending', focus: 'first' })} sx={{ color: '#626ed1', fontWeight: 700 }}>进入{item.area === 'scene' ? '场景管理' : '修改管理'}</Button>
            </Stack>
          ))}
        </Stack>}
  </Paper>
}
