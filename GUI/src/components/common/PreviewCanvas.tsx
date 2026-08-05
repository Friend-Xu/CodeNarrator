/** GUI Refactor Step 1：场景预览画布（从 App.tsx 提取）。 */

import { Box, Typography } from '@mui/material'
import { VideoCameraBackRounded } from '@mui/icons-material'
import type { ReactNode } from 'react'
import { Stack } from './Stack'

export function PreviewCanvas({ step = '001', compact = false, html = '', note = '', children }: { step?: string; compact?: boolean; html?: string; note?: string; children?: ReactNode }) {
  const wrap = { borderRadius: 3, bgcolor: '#171a2a', p: { xs: 1.5, md: 2.2 }, aspectRatio: compact ? '16/9' : '16/8.6', minHeight: compact ? undefined : 270, position: 'relative', overflow: 'hidden', boxShadow: 'inset 0 0 0 1px rgba(255,255,255,.08)' } as const
  if (html) return <Box aria-label={`Step ${step} 场景预览`} sx={{ ...wrap, '& img': { maxWidth: '100%', display: 'block' }, '& video': { maxWidth: '100%', display: 'block' } }} dangerouslySetInnerHTML={{ __html: html }} />
  return <Box aria-label="场景空预览" sx={wrap}><Stack sx={{ position: 'relative', color: 'white', alignItems: 'center', textAlign: 'center', gap: 1.2, px: 2 }}>{children ?? <><Box sx={{ width: 44, height: 44, borderRadius: 2, bgcolor: 'rgba(95,109,220,.25)', color: '#9da9ff', display: 'grid', placeItems: 'center' }}><VideoCameraBackRounded /></Box><Typography sx={{ fontSize: 14, color: '#d4d9ee', fontWeight: 700 }}>{note || '暂无场景画面'}</Typography><Typography sx={{ fontSize: 11, color: '#8a92b0' }}>每个脚本步骤渲染一个场景；确认场景后这里显示真实画面。</Typography></>}</Stack></Box>
}
