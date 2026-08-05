/** GUI Refactor Step 6：ProposalList——Proposed Changes（Master List）。
 * 展示：来源 / 影响 / 状态；禁止直接修改/编辑/调整控件。 */

import { Box, Chip, Paper, Typography } from '@mui/material'
import type { ProposedItem } from '../../hooks/useMutationFlow'

const sourceLabel: Record<string, string> = { assistant: 'Assistant', user: '用户意图', quality: '质量信号' }

export function ProposalList({ items, selectedId, onSelect }: {
  items: ProposedItem[]
  selectedId: string | null
  onSelect: (item: ProposedItem) => void
}) {
  if (items.length === 0) {
    return <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
      <Typography variant="body2" color="text.secondary">无待决提案——通过顶部「新建修改请求」创建，或等待质量信号。</Typography>
    </Paper>
  }
  return <Paper variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', overflow: 'hidden' }}>
    <Box sx={{ px: 2, py: 1.4, borderBottom: '1px solid #eef0f5' }}>
      <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Proposed Changes</Typography>
      <Typography variant="caption" color="text.secondary">来源：Assistant / 用户意图 / 质量信号（统一 Flow，不统一生命周期）</Typography>
    </Box>
    {items.map((item) => {
      const selected = selectedId === item.id
      return <Box
        key={`${item.kind}-${item.id}`}
        role="button"
        tabIndex={0}
        onClick={() => onSelect(item)}
        onKeyDown={(e) => { if (e.key === 'Enter') onSelect(item) }}
        sx={{ px: 2, py: 1.2, cursor: 'pointer', borderTop: '1px solid #f0f2f7', bgcolor: selected ? '#f4f5ff' : '#fff', '&:hover': { bgcolor: selected ? '#eef0ff' : '#fafbfe' } }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography sx={{ fontSize: 12.5, fontWeight: 800, color: '#3f4659', flex: 1, minWidth: 0 }}>{item.summary}</Typography>
          <Chip size="small" label={sourceLabel[item.source] ?? item.source} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10, height: 20 }} />
          {item.kind === 'correction' && <Chip size="small" label="时间修正" sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 10, height: 20 }} />}
        </Box>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>影响：{item.impactText} · 状态：Pending</Typography>
      </Box>
    })}
  </Paper>
}
