/** GUI Refactor Step 8B-1：Activity Stream（底部折叠条）+ 事件分级。
 * 冻结（Interaction Spec §4.1）：Event Log 非 Notification Center——
 * primary 事件（用户需要知道）突出显示；secondary 只进历史不打扰。 */

import { Box, Divider, Typography } from '@mui/material'
import { GraphicEqRounded, SmartToyRounded } from '@mui/icons-material'
import type { Event } from '../../types'
import { Stack } from '../common/Stack'

export function ActivityStream({ activities }: { activities: Event[] }) {
  return <Box component="aside" aria-label="活动流" sx={{ height: { xs: 76, md: 92 }, flexShrink: 0, display: 'flex', flexDirection: 'column', bgcolor: 'rgba(255,255,255,.86)', borderTop: '1px solid #e8eaf1', p: { xs: 1.2, md: 1.5 }, minWidth: 0 }}>
    <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ px: { xs: .5, md: 1 } }}>
      <Stack direction="row" spacing={1} alignItems="center">
        <Box sx={{ width: 26, height: 26, borderRadius: 1.6, bgcolor: '#eef0ff', color: '#626ed1', display: 'grid', placeItems: 'center' }}><GraphicEqRounded sx={{ fontSize: 15 }} /></Box>
        <Box><Typography sx={{ fontSize: 13, fontWeight: 800 }}>活动流</Typography></Box>
      </Stack>
      <Stack direction="row" spacing={1} alignItems="center">
        <Typography variant="caption" color="text.secondary">系统观察平面</Typography>
        <Box sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: '#4bc48b', boxShadow: '0 0 0 4px #e8f8f0' }} />
      </Stack>
    </Stack>
    <Divider sx={{ my: 1 }} />
    <Box sx={{ display: 'flex', gap: 1.2, overflowX: 'auto', flex: 1, minHeight: 0, px: { xs: .5, md: 1 }, '&::-webkit-scrollbar': { height: 5 }, '&::-webkit-scrollbar-thumb': { bgcolor: '#d5d8e3', borderRadius: 3 } }}>
      {activities.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ alignSelf: 'center' }}>无事件——操作后此处出现系统事件。</Typography>}
      {activities.map((event, index) => (
        <Box key={`${event.time}-${index}`} sx={{ flexShrink: 0, display: 'flex', alignItems: 'center', gap: 1, px: 1.4, py: .8, borderRadius: 2, bgcolor: index === 0 || event.level === 'primary' ? '#f4f5ff' : '#f7f8fc', border: '1px solid', borderColor: index === 0 || event.level === 'primary' ? '#dfe3ff' : '#eef0f5' }}>
          <Box sx={{ color: index === 0 || event.level === 'primary' ? '#626ed1' : '#7d8799', display: 'grid', placeItems: 'center', '& svg': { fontSize: 15 } }}>{event.icon}</Box>
          <Stack spacing={0}>
            <Typography sx={{ fontSize: 12, lineHeight: 1.35, fontWeight: index === 0 || event.level === 'primary' ? 700 : 500, whiteSpace: 'nowrap' }}>{event.message}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10.5 }}>{event.time}</Typography>
          </Stack>
        </Box>
      ))}
      <Box sx={{ flexShrink: 0, display: 'flex', alignItems: 'center', gap: .6, px: 1, alignSelf: 'center' }}>
        <SmartToyRounded sx={{ color: '#777fdb', fontSize: 14 }} />
        <Typography variant="caption" color="text.secondary">只记录系统事件，不承载对话或 Agent 思考。</Typography>
      </Box>
    </Box>
  </Box>
}
