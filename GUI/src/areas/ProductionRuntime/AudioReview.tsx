/** GUI Refactor Step 5：AudioReview——章节音频试听（默认折叠，不铺平）。 */

import { Box, Collapse, Paper, Typography } from '@mui/material'
import { GraphicEqRounded } from '@mui/icons-material'
import { Stack } from '../../components/common/Stack'

export function AudioReview({ chapters, open, onToggle }: {
  chapters: { chapter_id: string; audio_artifact: string; duration: number }[] | undefined
  open: boolean
  onToggle: () => void
}) {
  const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''
  if (!chapters || chapters.length === 0) return null
  return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Box component="button" role="button" tabIndex={0} onClick={onToggle} sx={{ display: 'flex', alignItems: 'center', gap: 1, width: '100%', bgcolor: 'transparent', border: 'none', cursor: 'pointer', p: 0, textAlign: 'left' }}>
      <GraphicEqRounded sx={{ color: '#626ed1', fontSize: 18 }} />
      <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>音频试听 · {chapters.length} 章</Typography>
      <Typography variant="caption" color="text.secondary">{open ? '（收起）' : '（展开）'}</Typography>
    </Box>
    <Collapse in={open}>
      <Stack spacing={.8} sx={{ mt: 1.4 }}>
        {chapters.map((c) => (
          <Paper key={c.chapter_id} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
            <Typography sx={{ fontSize: 11.5, fontWeight: 700, color: '#3f4659', flexShrink: 0 }}>{c.chapter_id}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ flexShrink: 0 }}>{c.duration.toFixed(1)}s</Typography>
            <audio controls preload="none" src={`${BACKEND}/api/media/${c.audio_artifact}`} style={{ height: 28, flex: 1, minWidth: 0 }} />
          </Paper>
        ))}
      </Stack>
    </Collapse>
  </Paper>
}
