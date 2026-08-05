/** GUI Refactor Step 1：区块标题（从 App.tsx 提取）。 */

import { Box, Typography } from '@mui/material'
import type { ReactNode } from 'react'
import { Stack } from './Stack'

export function SectionHeading({ eyebrow, title, detail, action }: { eyebrow: string; title: string; detail?: string; action?: ReactNode }) {
  return <Stack direction="row" justifyContent="space-between" alignItems="flex-end" sx={{ mb: 2.5, gap: 2 }}><Box><Typography sx={{ color: '#6973c9', fontWeight: 800, letterSpacing: 1.3, fontSize: 11, textTransform: 'uppercase' }}>{eyebrow}</Typography><Typography variant="h5" sx={{ mt: .45, fontWeight: 800, letterSpacing: -.6, color: '#242938' }}>{title}</Typography>{detail && <Typography variant="body2" color="text.secondary" sx={{ mt: .5 }}>{detail}</Typography>}</Box>{action}</Stack>
}
