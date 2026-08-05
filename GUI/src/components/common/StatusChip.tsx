/** GUI Refactor Step 1：状态徽章（从 App.tsx 提取）。 */

import { Box, Chip } from '@mui/material'
import type { Tone } from '../../types'
import { statusLabels, toneStyles } from './labels'

export function StatusChip({ label, tone }: { label: string; tone: Tone }) {
  const style = toneStyles[tone]
  return <Chip size="small" label={statusLabels[label] ?? label} icon={<Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: style.color }} />} sx={{ bgcolor: style.background, color: style.color, border: `1px solid ${style.border}`, fontWeight: 700, fontSize: 11, '& .MuiChip-icon': { ml: 1, mr: -0.5 } }} />
}
