/** GUI Refactor Step 7：ChapterTree——Story Blueprint（章节折叠树，默认收起）。
 * 只读：Hook / Payoff / 口播 / 画面意图——修改请走修改管理的提案链路。
 * Forbidden：修改场景 / 修改时间线 / 直接编辑生产素材。 */

import { useState } from 'react'
import { Box, Collapse, IconButton, Paper, Typography } from '@mui/material'
import { ExpandMoreRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'

export function ChapterTree() {
  const { projection: proj } = useWorkspace()
  // 默认全部折叠——蓝图是意图概览，按需展开单章
  const [openChapters, setOpenChapters] = useState<Record<string, boolean>>({})

  const toggle = (chapterId: string) => setOpenChapters((prev) => ({ ...prev, [chapterId]: !prev[chapterId] }))

  return <Paper variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', overflow: 'hidden' }}>
    <Box sx={{ px: 2.2, py: 1.6, borderBottom: '1px solid #eef0f5' }}>
      <Typography sx={{ fontWeight: 800, fontSize: 14 }}>Story Blueprint</Typography>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>章节结构（开场钩子 → 口播 → 画面）——只读视图，修改请走修订提案。</Typography>
    </Box>
    {(proj?.review ?? []).length === 0
      ? <Box sx={{ p: 2.4 }}><Typography variant="body2" color="text.secondary">尚无章节——创建工作区后此处投影章节、钩子与口播。</Typography></Box>
      : <Box sx={{ p: 1.8 }}>{proj!.review.map((ch) => {
        const open = !!openChapters[ch.chapter_id]
        return <Paper key={ch.chapter_id} variant="outlined" sx={{ borderRadius: 2.5, borderColor: '#e9ebf2', mb: 1.2, overflow: 'hidden' }}>
          <Box
            role="button"
            tabIndex={0}
            onClick={() => toggle(ch.chapter_id)}
            onKeyDown={(e) => { if (e.key === 'Enter') toggle(ch.chapter_id) }}
            sx={{ px: 1.6, py: 1.1, display: 'flex', alignItems: 'center', cursor: 'pointer', bgcolor: open ? '#fafbfe' : '#fff', '&:hover': { bgcolor: '#f6f7fb' } }}
          >
            <IconButton size="small" sx={{ transform: open ? 'rotate(180deg)' : 'none', transition: 'transform .2s', color: '#8a91a0', mr: .5 }}>
              <ExpandMoreRounded fontSize="small" />
            </IconButton>
            <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>{ch.chapter_id} · {ch.title}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ ml: 1 }}>{ch.nodes.length} 个节点</Typography>
          </Box>
          <Collapse in={open}>
            <Box sx={{ px: 1.6, pb: 1.4, pt: .2 }}>
              {ch.nodes.map((n) => <Box key={n.id} sx={{ borderLeft: '3px solid #e3e7f2', pl: 1.4, py: .5 }}>
                {n.hook && <Typography sx={{ fontSize: 12, color: '#5264c8', fontWeight: 700 }}>钩子 · {n.hook}</Typography>}
                {n.payoff && <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>payoff · {n.payoff}</Typography>}
                <Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', mt: .3 }}>{n.narration_text}</Typography>
                {n.visual_goal && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>画面 · {n.visual_goal}{n.shot_plan ? ` — ${n.shot_plan}` : ''}</Typography>}
              </Box>)}
            </Box>
          </Collapse>
        </Paper>
      })}</Box>}
  </Paper>
}
