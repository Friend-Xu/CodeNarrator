/** GUI Refactor Step 5：SubtitlePreview——字幕轨只读（无编辑；修改走时间修正）。 */

import { Box, Collapse, Paper, Typography } from '@mui/material'
import { SubtitlesRounded } from '@mui/icons-material'
import { useState } from 'react'
import { Stack } from '../../components/common/Stack'
import type { TimelineView } from '../../types'

export function SubtitlePreview({ timeline, open, onToggle }: {
  timeline: TimelineView
  open: boolean
  onToggle: () => void
}) {
  const [focus, setFocus] = useState<number | null>(null)
  const sub = timeline.tracks?.find((t) => t.type === 'subtitle')
  const items = sub?.items ?? []
  const fmtTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}.${Math.round((s % 1) * 10)}`

  if (!timeline.exists || items.length === 0) return null
  return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Box component="button" role="button" tabIndex={0} onClick={onToggle} sx={{ display: 'flex', alignItems: 'center', gap: 1, width: '100%', bgcolor: 'transparent', border: 'none', cursor: 'pointer', p: 0, textAlign: 'left' }}>
      <SubtitlesRounded sx={{ color: '#626ed1', fontSize: 18 }} />
      <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>字幕预览 · {items.length} 条</Typography>
      <Typography variant="caption" color="text.secondary">{open ? '（收起）' : '（展开）'}</Typography>
    </Box>
    <Collapse in={open}>
      <Stack spacing={.6} sx={{ mt: 1.4, maxHeight: 260, overflowY: 'auto', pr: 1 }}>
        {items.map((it, i) => (
          <Paper key={`${it.start}-${i}`} onClick={() => setFocus(i)} variant="outlined"
            sx={{ px: 1.4, py: .8, borderRadius: 2, cursor: 'pointer', borderColor: focus === i ? '#8c96ed' : '#e9ebf2', bgcolor: focus === i ? '#eef0ff' : '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2, '&:hover': { borderColor: '#8c96ed' } }}>
            <Typography variant="caption" sx={{ fontSize: 10.5, color: '#626ed1', fontWeight: 700, flexShrink: 0, width: 98 }}>{fmtTime(it.start)} – {fmtTime(it.end)}</Typography>
            <Typography variant="body2" sx={{ fontSize: 12, color: '#3f4659', flex: 1, minWidth: 0 }}>{it.text ?? it.ref}</Typography>
          </Paper>
        ))}
      </Stack>
    </Collapse>
  </Paper>
}
