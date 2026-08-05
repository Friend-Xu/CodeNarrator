/** GUI Refactor Step 6：MutationView（修改管理）——Mutation Handling Area。
 * Owns：Proposed Changes（Review/Accept/Reject）+ Applied Corrections（只读）
 * + 新建 Mutation Request（意图 → 提案，页面内非 Dialog）。
 * Forbidden：Direct Edit Artifact / 处理场景提案。 */

import { Box, Button, Collapse, CircularProgress, Paper, TextField, Typography } from '@mui/material'
import { AddRounded, SendRounded } from '@mui/icons-material'
import { useMutationFlow } from '../../hooks/useMutationFlow'
import { SectionHeading } from '../../components/common/SectionHeading'
import { Stack } from '../../components/common/Stack'
import { useWorkspace } from '../../app/WorkspaceContext'
import { ProposalList } from './ProposalList'
import { ProposalDetail } from './ProposalDetail'
import { CorrectionHistory } from './CorrectionHistory'

export function MutationView() {
  const {
    proposedChanges, appliedCount, selectedId, detail,
    requestOpen, setRequestOpen, requestIntent, setRequestIntent,
    loadDetail, decide, createRequest,
  } = useMutationFlow()
  const { busy } = useWorkspace()

  const selectedItem = proposedChanges.find((i) => i.id === selectedId) ?? null

  return <Box>
    <SectionHeading eyebrow="Mutation Handling · 04" title="修改管理" detail="哪里需要改变？——Mutation Flow 处理场（Proposal before mutation，无直接编辑）" action={
      <Button size="small" variant="outlined" startIcon={<AddRounded />} onClick={() => setRequestOpen((v) => !v)} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{requestOpen ? '收起' : '新建修改请求'}</Button>
    } />
    <Collapse in={requestOpen}>
      <Paper variant="outlined" sx={{ p: 2, borderRadius: 3.5, borderColor: '#dfe3ff', bgcolor: '#fafbff', mb: 1.5 }}>
        <Stack direction="row" spacing={1.2} alignItems="center" flexWrap="wrap">
          <TextField size="small" fullWidth={false} sx={{ flex: 1, minWidth: 260 }} placeholder="修改意图（如：把 Agent 部分讲浅一点 / 第三章缩短到 60 秒）" value={requestIntent} onChange={(e) => setRequestIntent(e.target.value)} />
          <Button size="small" variant="contained" startIcon={busy === 'modPropose' ? <CircularProgress size={13} color="inherit" /> : <SendRounded />} onClick={createRequest} disabled={busy !== null || !requestIntent.trim()} sx={{ bgcolor: '#626ed1' }}>{busy === 'modPropose' ? '生成提案中…' : '生成提案'}</Button>
        </Stack>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>输入意图 → AI 生成候选 Proposal（含影响范围）→ 你在详情中确认——意图本身不产生任何变更。</Typography>
      </Paper>
    </Collapse>
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(360px, .9fr)' }, gap: 2, alignItems: 'start' }}>
      <ProposalList items={proposedChanges} selectedId={selectedId} onSelect={(item) => loadDetail(item)} />
      <ProposalDetail item={selectedItem} detail={detail} onDecide={decide} />
    </Box>
    <Box sx={{ mt: 1.5 }}>
      <CorrectionHistory count={appliedCount} />
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>批准后停留当前上下文——重生成进度由顶部状态条 + 制作交付 Pipeline 承载（不自动跳转）。</Typography>
  </Box>
}
