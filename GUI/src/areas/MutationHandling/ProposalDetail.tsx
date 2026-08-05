/** GUI Refactor Step 6：ProposalDetail——决策空间（Master-Detail 的 Detail）。
 * 冻结：Before/After/Impact + Approve/Reject；无直接修改控件。
 * Dialog 只允许删除/危险操作确认——提案审查不是 Dialog。 */

import { Box, Button, CircularProgress, Paper, Typography } from '@mui/material'
import { CheckRounded, CloseRounded, InfoRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { Stack } from '../../components/common/Stack'
import type { ProposedItem } from '../../hooks/useMutationFlow'
import type { ModificationProposalView } from '../../types'

const opLabel = (op: string) => ({ simplify_narrative: '简化讲解', shorten: '缩短', expand: '展开', remove: '删除', rewrite: '改写' })[op] ?? op

export function ProposalDetail({ item, detail, onDecide }: {
  item: ProposedItem | null
  detail: ModificationProposalView | null
  onDecide: (item: ProposedItem, approve: boolean) => void
}) {
  const { busy } = useWorkspace()

  if (!item) {
    return <Paper variant="outlined" sx={{ p: 3, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', height: '100%', display: 'grid', placeItems: 'center' }}>
      <Stack direction="row" spacing={1} alignItems="center"><InfoRounded sx={{ color: '#9aa1b1' }} /><Typography variant="body2" color="text.secondary">选择左侧提案查看详情——批准前理解影响（Human understands impact → Approve）。</Typography></Stack>
    </Paper>
  }

  const candidate = detail?.candidate ?? {}
  const impact = detail?.expected_impact
  const isCorrection = item.kind === 'correction'

  return <Paper variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', overflow: 'hidden' }}>
    <Box sx={{ px: 2.2, py: 1.6, borderBottom: '1px solid #eef0f5' }}>
      <Typography sx={{ fontWeight: 800, fontSize: 14 }}>{isCorrection ? '时间修正提案' : 'Mutation Proposal'}</Typography>
      <Typography variant="body2" sx={{ mt: .4, fontWeight: 600 }}>{item.summary}</Typography>
      <Typography variant="caption" color="text.secondary">{item.id} · 操作：{detail ? opLabel(detail.operation) : '—'}</Typography>
    </Box>
    <Box sx={{ px: 2.2, py: 1.8 }}>
      <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Before / After</Typography>
      <Stack spacing={.8}>
        {Object.entries(candidate).map(([k, v]) => {
          const text = String(v ?? '')
          const isDelta = k === 'delta' || k === 'delta_sec'
          return <Paper key={k} variant="outlined" sx={{ px: 1.5, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}>
            <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700 }}>{k}</Typography>
            <Typography variant="body2" sx={{ fontSize: 12.5, color: '#3f4659', lineHeight: 1.55, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{text}</Typography>
            {isDelta && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{candidate.before ? `before: ${candidate.before}` : ''}{candidate.after ? `  after: ${candidate.after}` : ''}</Typography>}
          </Paper>
        })}
        {Object.keys(candidate).length === 0 && <Typography variant="body2" color="text.secondary">加载中…</Typography>}
      </Stack>
      <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6, mt: 1.6 }}>Impact</Typography>
      {impact && <Stack spacing={.5}>
        {impact.artifacts_stale.length > 0 && <Typography variant="caption" color="text.secondary">失效：{impact.artifacts_stale.join('、')}（Timeline vN+1）</Typography>}
        {impact.voice_regeneration && <Typography variant="caption" color="text.secondary">配音需重生成</Typography>}
        {impact.scenes.length > 0 && <Typography variant="caption" color="text.secondary">场景：{impact.scenes.join('、')}</Typography>}
      </Stack>}
      {!impact && !isCorrection && <Typography variant="caption" color="text.secondary">影响范围加载中…</Typography>}
    </Box>
    <Box sx={{ px: 2.2, py: 1.4, borderTop: '1px solid #eef0f5', display: 'flex', justifyContent: 'flex-end', gap: 1 }}>
      <Button size="small" variant="outlined" color="error" startIcon={busy === 'modReject' ? <CircularProgress size={13} /> : <CloseRounded />} onClick={() => onDecide(item, false)} disabled={busy !== null} sx={{ borderColor: '#f2d8d8' }}>Reject</Button>
      <Button size="small" variant="contained" startIcon={busy === 'modApprove' ? <CircularProgress size={13} color="inherit" /> : <CheckRounded />} onClick={() => onDecide(item, true)} disabled={busy !== null} sx={{ bgcolor: '#16845b' }}>{busy === 'modApprove' ? '应用中…' : isCorrection ? 'Confirm' : 'Approve'}</Button>
    </Box>
  </Paper>
}
