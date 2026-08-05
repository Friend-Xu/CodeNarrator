/** GUI Refactor Step 8C：SystemContextDrawer——Transparency Layer（正式架构组件）。
 * 定位：用户理解 Agent 决策依据的只读解释层——不是 Debug 面板/Inspector。
 * 架构：Backend Projection → Context Adapter → SystemContextViewModel → Drawer
 * （Drawer 只吃 ViewModel，不直接消费 domain object）。
 * 四 Tab：Why? / Impact / Pending Context / Recovery Plan。
 * 冻结：只解释与导航——无 Apply/Execute/Resolve；决策在对应 Area 人工完成。 */

import { Box, Button, Chip, Divider, Drawer, Paper, Typography } from '@mui/material'
import { ArrowForwardRounded, AutoAwesomeRounded, FactCheckRounded, LayersRounded, PsychologyRounded, RestoreRounded, WarningAmberRounded } from '@mui/icons-material'
import type { ReactNode } from 'react'
import { Stack } from '../common/Stack'
import type { SystemContextViewModel } from '../../lib/systemContext'

export type SystemContextTab = 'why' | 'impact' | 'pending' | 'recovery'

const TABS: { key: SystemContextTab; label: string; icon: ReactNode }[] = [
  { key: 'why', label: 'Why?', icon: <PsychologyRounded sx={{ fontSize: 15 }} /> },
  { key: 'impact', label: 'Impact', icon: <AutoAwesomeRounded sx={{ fontSize: 15 }} /> },
  { key: 'pending', label: 'Pending Context', icon: <FactCheckRounded sx={{ fontSize: 15 }} /> },
  { key: 'recovery', label: 'Recovery Plan', icon: <LayersRounded sx={{ fontSize: 15 }} /> },
]

export function SystemContextDrawer({ viewModel, open, onClose, busy, tab, setTab, onExplain, onImpact, onPlan, onNavigateMutation, onNavigateProduction }: {
  viewModel: SystemContextViewModel
  open: boolean
  onClose: () => void
  busy: string | null
  tab: SystemContextTab
  setTab: (t: SystemContextTab) => void
  onExplain: () => void
  onImpact: () => void
  onPlan: () => void
  onNavigateMutation: () => void
  onNavigateProduction: () => void
}) {
  return <Drawer anchor="right" open={open} onClose={onClose} slotProps={{ paper: { sx: { width: { xs: '100%', sm: 460 }, p: 2.2 } } }}>
    <Typography sx={{ fontWeight: 900, fontSize: 15 }}>System Context · 查看依据</Typography>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.4 }}>AI 为什么提出这个决策——解释层只查看与导航，决策在对应 Area 人工完成。</Typography>
    <Chip size="small" label={`subject · ${viewModel.subject}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10.5, mb: 1.6 }} />

    <Box sx={{ display: 'flex', gap: .6, mb: 1.8, flexWrap: 'wrap' }}>
      {TABS.map((t) => <Button key={t.key} size="small" variant={tab === t.key ? 'contained' : 'outlined'} startIcon={t.icon} onClick={() => setTab(t.key)} sx={tab === t.key ? { bgcolor: '#626ed1' } : { borderColor: '#dfe2f2', color: '#626ed1' }}>{t.label}</Button>)}
    </Box>

    {tab === 'why' && (
      viewModel.why.available
        ? <Stack spacing={1.2}>
            <Paper variant="outlined" sx={{ p: 1.6, borderRadius: 2.5, borderColor: '#f7dfac', bgcolor: '#fffaf0' }}>
              <Typography variant="body2" sx={{ fontSize: 13, color: '#5c5240', lineHeight: 1.7 }}>{viewModel.why.summary}</Typography>
            </Paper>
            <Box>
              <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Agent reasoning summary</Typography>
              <Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', lineHeight: 1.6 }}>{viewModel.why.summary}</Typography>
            </Box>
            <Box>
              <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Evidence（句子级追溯）</Typography>
              <Stack spacing={.5}>
                {viewModel.why.evidence.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>无。</Typography>}
                {viewModel.why.evidence.map((ev, i) => (
                  <Paper key={i} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}>
                    <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                      <Chip size="small" label={ev.source} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10 }} />
                      <Typography variant="caption" sx={{ fontSize: 11.5, fontWeight: 700, color: '#5264c8' }}>{ev.ref}</Typography>
                    </Stack>
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{ev.detail}</Typography>
                  </Paper>
                ))}
              </Stack>
            </Box>
            <Box>
              <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Source artifact</Typography>
              <Chip size="small" label={viewModel.why.source} sx={{ bgcolor: '#f3f5f8', color: '#6b7280', fontWeight: 700, fontSize: 10.5 }} />
            </Box>
            <Button size="small" variant="outlined" startIcon={<PsychologyRounded />} onClick={onExplain} disabled={busy !== null} sx={{ alignSelf: 'flex-start', borderColor: '#dfe2f2', color: '#626ed1' }}>重新解释</Button>
          </Stack>
        : <Paper variant="outlined" sx={{ p: 2, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
            <Typography variant="body2" color="text.secondary">未解释——点击「Why?」运行生产事实解释（确定性模板，无 LLM）。</Typography>
            <Button size="small" variant="contained" startIcon={<PsychologyRounded />} onClick={onExplain} sx={{ mt: 1.4, bgcolor: '#626ed1' }}>运行解释</Button>
          </Paper>
    )}

    {tab === 'impact' && (
      viewModel.impact.available
        ? <Stack spacing={1.2}>
            <Typography variant="body2" sx={{ fontSize: 12.5, color: '#4d5468', lineHeight: 1.6 }}>如果接受变更，会影响：</Typography>
            <Stack spacing={.5}>
              {viewModel.impact.artifacts.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12.5 }}>无下游依赖。</Typography>}
              {viewModel.impact.artifacts.map((a) => (
                <Paper key={a.name} variant="outlined" sx={{ px: 1.4, py: .8, borderRadius: 2, borderColor: a.state === 'direct' ? '#f7dfac' : '#e9ebf2', bgcolor: a.state === 'direct' ? '#fffaf0' : '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <WarningAmberRounded sx={{ fontSize: 14, color: '#b56b11' }} />
                  <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', flex: 1 }}>{a.name}</Typography>
                  <Chip size="small" label={a.state} sx={{ bgcolor: a.state === 'direct' ? '#fff0d9' : '#f3f5f8', color: a.state === 'direct' ? '#8a5a10' : '#6b7280', fontWeight: 700, fontSize: 10 }} />
                </Paper>
              ))}
            </Stack>
            {viewModel.impact.unaffected.length > 0 && <>
              <Divider />
              <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .6 }}>Unaffected</Typography>
              <Stack direction="row" spacing={.6} flexWrap="wrap" useFlexGap>
                {viewModel.impact.unaffected.map((u) => <Chip key={u} size="small" label={u} sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 10.5 }} />)}
              </Stack>
            </>}
            <Button size="small" variant="outlined" startIcon={<AutoAwesomeRounded />} onClick={onImpact} disabled={busy !== null} sx={{ alignSelf: 'flex-start', borderColor: '#dfe2f2', color: '#626ed1' }}>重新分析影响</Button>
          </Stack>
        : <Paper variant="outlined" sx={{ p: 2, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
            <Typography variant="body2" color="text.secondary">未分析——点击「Impact」查看 timeline 变更的影响范围（解释性投影，不决定生产动作）。</Typography>
            <Button size="small" variant="contained" startIcon={<AutoAwesomeRounded />} onClick={onImpact} sx={{ mt: 1.4, bgcolor: '#626ed1' }}>运行影响分析</Button>
          </Paper>
    )}

    {tab === 'pending' && (
      <Stack spacing={1.2}>
        <Typography variant="caption" color="text.secondary">等待用户决策的事项（attention item 聚合展示）——处理仍在对应 Area。</Typography>
        {viewModel.pending.count === 0
          ? <Paper variant="outlined" sx={{ p: 2, borderRadius: 2.5, borderColor: '#e5e8f0' }}><Typography variant="body2" color="text.secondary">无待决策事项。</Typography></Paper>
          : <Stack spacing={.8}>
              {viewModel.pending.items.map((item) => (
                <Paper key={`${item.kind}-${item.id}`} variant="outlined" sx={{ px: 1.5, py: 1.1, borderRadius: 2.5, borderColor: '#e5e8f0', bgcolor: '#fbfcff' }}>
                  <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                    <Chip size="small" label={{ scene_proposal: '场景', modification: '修改', correction: '时间修正' }[item.kind]} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 10 }} />
                    <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659', flex: 1, minWidth: 0 }}>{item.summary}</Typography>
                  </Stack>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>{item.id}{item.source ? ` · source: ${item.source}` : ''}</Typography>
                </Paper>
              ))}
            </Stack>}
        <Button size="small" variant="contained" endIcon={<ArrowForwardRounded />} onClick={onNavigateMutation} disabled={viewModel.pending.count === 0} sx={{ alignSelf: 'flex-start', bgcolor: '#626ed1' }}>查看提案 → 修改管理</Button>
      </Stack>
    )}

    {tab === 'recovery' && (
      viewModel.recovery.available
        ? <Stack spacing={1.2}>
            <Typography variant="caption" color="text.secondary">{viewModel.recovery.status}</Typography>
            <Typography sx={{ fontWeight: 800, fontSize: 12.5, mb: .4 }}>Next steps</Typography>
            <Stack spacing={.6}>
              {viewModel.recovery.nextSteps.map((s, i) => (
                <Paper key={i} variant="outlined" sx={{ px: 1.4, py: .9, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe', display: 'flex', alignItems: 'center', gap: 1.2 }}>
                  <Typography sx={{ fontSize: 12, fontWeight: 800, color: '#8a91a0', width: 22 }}>{i + 1}</Typography>
                  <Typography sx={{ fontSize: 12.5, fontWeight: 700, color: '#3f4659' }}>{s}</Typography>
                </Paper>
              ))}
            </Stack>
            <Divider />
            <Typography variant="caption" color="text.secondary">恢复执行在「制作交付」Area（Approval 只授权不执行——本面板不做任何动作）。</Typography>
            <Button size="small" variant="contained" endIcon={<ArrowForwardRounded />} onClick={onNavigateProduction} sx={{ alignSelf: 'flex-start', bgcolor: '#626ed1' }}>进入制作交付</Button>
          </Stack>
        : <Paper variant="outlined" sx={{ p: 2, borderRadius: 2.5, borderColor: '#e5e8f0' }}>
            <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
              <RestoreRounded sx={{ fontSize: 17, color: '#8a91a0' }} />
              <Typography variant="body2" color="text.secondary">未生成恢复计划——先分析影响，或直接进入制作交付查看生产状态。</Typography>
            </Stack>
            <Stack direction="row" spacing={1}>
              <Button size="small" variant="contained" startIcon={<LayersRounded />} onClick={onPlan} sx={{ bgcolor: '#626ed1' }}>生成恢复计划</Button>
              <Button size="small" variant="outlined" endIcon={<ArrowForwardRounded />} onClick={onNavigateProduction} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>进入制作交付</Button>
            </Stack>
          </Paper>
    )}
  </Drawer>
}
