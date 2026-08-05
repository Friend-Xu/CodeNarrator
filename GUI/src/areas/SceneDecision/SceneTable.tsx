/** GUI Refactor Step 4：SceneTable——场景列表（章节分组表格）。
 * 密度控制：行高紧凑，41+ 行靠筛选/搜索收敛；不允许平铺卡片、不允许内嵌 audio。 */

import { Box, Chip, MenuItem, Paper, Select, TextField, Typography } from '@mui/material'
import type { SceneStep } from '../../hooks/useSceneDecision'
import { sceneTypeLabels } from '../../components/common/labels'

export function SceneTable({ chapters, chapterOptions, chapterFilter, setChapterFilter, statusFilter, setStatusFilter, selectedStepId, setSelectedStepId, pendingByStep }: {
  chapters: { chapter_id: string; theme: string; steps: SceneStep[] }[]
  chapterOptions: string[]
  chapterFilter: string
  setChapterFilter: (v: string) => void
  statusFilter: string
  setStatusFilter: (v: string) => void
  selectedStepId: string | null
  setSelectedStepId: (v: string) => void
  pendingByStep: Map<string, { proposal_id: string }>
}) {
  return <Paper variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', overflow: 'hidden' }}>
    <Box sx={{ p: 2, display: 'flex', gap: 1.2, flexWrap: 'wrap', alignItems: 'center', borderBottom: '1px solid #eef0f5' }}>
      <Select size="small" value={chapterFilter} onChange={(e) => setChapterFilter(e.target.value)} sx={{ minWidth: 140, fontSize: 12.5, '& .MuiOutlinedInput-input': { py: .8 } }}>
        <MenuItem value="all">全部章节</MenuItem>
        {chapterOptions.map((c) => <MenuItem key={c} value={c}>{c}</MenuItem>)}
      </Select>
      <Select size="small" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} sx={{ minWidth: 120, fontSize: 12.5, '& .MuiOutlinedInput-input': { py: .8 } }}>
        <MenuItem value="all">全部状态</MenuItem>
        <MenuItem value="pending">待确认</MenuItem>
        <MenuItem value="confirmed">已确认</MenuItem>
      </Select>
      <TextField size="small" placeholder="搜索场景…" sx={{ flex: 1, minWidth: 160, '& .MuiOutlinedInput-root': { fontSize: 12.5 } }} />
    </Box>
    <Box sx={{ maxHeight: { md: 'calc(100vh - 340px)' }, overflowY: 'auto' }}>
      {chapters.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>无场景——故事蓝图完成后生成场景提案。</Typography>}
      {chapters.map((ch) => (
        <Box key={ch.chapter_id}>
          <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#5264c8', px: 2, py: 1, bgcolor: '#f8f9fd' }}>{ch.chapter_id} · {ch.theme}（{ch.steps.length}）</Typography>
          {ch.steps.map((s) => {
            const pending = pendingByStep.has(s.step_id)
            const selected = selectedStepId === s.step_id
            return <Box
              key={s.step_id}
              role="button"
              tabIndex={0}
              onClick={() => setSelectedStepId(s.step_id)}
              onKeyDown={(e) => { if (e.key === 'Enter') setSelectedStepId(s.step_id) }}
              sx={{ px: 2, py: 1.1, display: 'flex', alignItems: 'center', gap: 1.2, cursor: 'pointer', borderTop: '1px solid #f0f2f7', bgcolor: selected ? '#f4f5ff' : '#fff', '&:hover': { bgcolor: selected ? '#eef0ff' : '#fafbfe' } }}
            >
              <Typography sx={{ fontSize: 11.5, fontWeight: 800, color: '#626ed1', width: 52, flexShrink: 0 }}>{s.step_id}</Typography>
              <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.title}</Typography>
              <Chip size="small" label={sceneTypeLabels[s.type] ?? s.type} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10, height: 20 }} />
              {s.scene?.confirmed
                ? <Chip size="small" label="已确认" sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10, height: 20 }} />
                : pending
                  ? <Chip size="small" label="待确认" sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10, height: 20 }} />
                  : <Chip size="small" label="未生成" sx={{ bgcolor: '#f3f5f8', color: '#8a91a0', fontWeight: 700, fontSize: 10, height: 20 }} />}
            </Box>
          })}
        </Box>
      ))}
    </Box>
  </Paper>
}
