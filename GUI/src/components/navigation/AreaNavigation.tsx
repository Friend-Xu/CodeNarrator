/** GUI Refactor Step 2.3：Area Navigation（5 Area + Availability 徽章）。
 * Interaction Spec §4.2：Active / Attention / Available / Locked。
 * Locked 行为冻结：不是 disabled——点击显示 Area Preview + Prerequisite Explanation
 * + Workbench Routing。 */

import { Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Paper, Typography } from '@mui/material'
import {
  CheckCircleRounded, InfoRounded, LockRounded, WarningAmberRounded,
} from '@mui/icons-material'
import { useState } from 'react'
import { AREAS, useWorkspace, type AreaId } from '../../app/WorkspaceContext'
import { deriveAvailability, LOCKED_REASONS, type Availability } from '../../hooks/useAreaAvailability'
import { Stack } from '../common/Stack'

const availabilityLabel: Record<Availability, string> = {
  active: '当前', attention: '待处理', available: '可进入', locked: '锁定',
}

const toneOf: Record<Availability, { color: string; bg: string; ring: string; badge: string | null }> = {
  active: { color: '#4e5ac3', bg: '#eef0ff', ring: '#8c96ed', badge: null },
  attention: { color: '#b56b11', bg: '#fff7e8', ring: '#f7dfac', badge: '●' },
  available: { color: '#333a4e', bg: 'transparent', ring: '#e6e9f1', badge: null },
  locked: { color: '#9aa1b1', bg: '#f3f5f8', ring: '#e3e7ee', badge: '🔒' },
}

export function AreaNavigation() {
  const { projection, currentArea, navigateArea } = useWorkspace()
  const availability = deriveAvailability(projection, currentArea)
  const [lockedTarget, setLockedTarget] = useState<AreaId | null>(null)

  const locked = lockedTarget ? AREAS.find((a) => a.id === lockedTarget)! : null

  return <Box component="nav" aria-label="工作区导航" sx={{ width: { xs: 68, md: 84 }, flexShrink: 0, borderRight: '1px solid #e9ebf2', bgcolor: 'rgba(255,255,255,.86)', py: 2, px: 1, display: 'flex', flexDirection: 'column', gap: .6 }}>
    {AREAS.map(({ id, label }) => {
      const st = availability[id]
      const t = toneOf[st]
      return <Button
        key={id}
        fullWidth
        onClick={() => {
          if (st === 'locked') setLockedTarget(id)
          else navigateArea(id, { reason: 'user_navigation' })
        }}
        sx={{ borderRadius: 2, px: .6, py: 1.1, display: 'flex', flexDirection: 'column', gap: .45, minWidth: 0, textTransform: 'none', color: st === 'locked' ? '#9aa1b1' : t.color, bgcolor: st === 'active' || st === 'attention' ? t.bg : 'transparent', fontWeight: 700, border: `1px solid ${st === 'active' || st === 'attention' ? t.ring : 'transparent'}`, '&:hover': { bgcolor: t.bg } }}
      >
        <Box component="span" sx={{ display: 'grid', placeItems: 'center' }}>{t.badge}</Box>
        <Typography sx={{ fontSize: 10.5, fontWeight: 700, lineHeight: 1.2 }}>{label}</Typography>
        {st === 'attention' && <Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: '#b56b11' }} />}
      </Button>
    })}

    {/* Locked 行为：Area Preview + Prerequisite Explanation + Workbench Routing */}
    <Dialog open={locked !== null} onClose={() => setLockedTarget(null)} fullWidth maxWidth="xs">
      <DialogTitle sx={{ fontWeight: 800 }}>{locked?.label} · 当前不可进入</DialogTitle>
      <DialogContent>
        {locked && <Stack spacing={1.5}>
          <Stack direction="row" spacing={1} alignItems="flex-start">
            <LockRounded sx={{ color: '#9aa1b1', fontSize: 18, mt: .2 }} />
            <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.6 }}>{LOCKED_REASONS[locked.id]}</Typography>
          </Stack>
          <Paper variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fafbfe' }}>
            <Stack direction="row" spacing={.8} alignItems="center" sx={{ mb: .4 }}>
              <InfoRounded sx={{ fontSize: 15, color: '#626ed1' }} />
              <Typography sx={{ fontSize: 12, fontWeight: 800 }}>前置条件</Typography>
            </Stack>
            <Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.5 }}>满足前置条件后本区域自动解锁——先完成上游步骤。</Typography>
          </Paper>
        </Stack>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => { setLockedTarget(null); navigateArea('workbench', { reason: 'user_navigation' }) }} startIcon={<CheckCircleRounded />} sx={{ color: '#626ed1' }}>返回工作台查看下一步</Button>
        <Button onClick={() => setLockedTarget(null)}>关闭</Button>
      </DialogActions>
    </Dialog>
  </Box>
}

export function AreaAvailabilityBadge({ area }: { area: AreaId }) {
  const { projection, currentArea } = useWorkspace()
  const availability = deriveAvailability(projection, currentArea)[area]
  const t = toneOf[availability]
  return <Stack direction="row" spacing={.6} alignItems="center">
    {availability === 'attention' && <WarningAmberRounded sx={{ fontSize: 13, color: '#b56b11' }} />}
    <Typography sx={{ fontSize: 10.5, fontWeight: 800, color: t.color }}>{availabilityLabel[availability]}</Typography>
  </Stack>
}
