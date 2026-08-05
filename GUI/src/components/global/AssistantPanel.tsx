/** GUI Refactor Step 8B-1：AssistantPanel——常驻 AI 入口（C-076 ②：唯一 AI 入口）。
 * 内容：三动作（Why? / What changes? / Proceed?）+ Chat + ⋮ System Context。
 * 冻结（8B-1）：只发起意图与解释——不执行业务动作；Chat 的 action 按钮只导航
 * （emitIntent → navigateArea），决策在对应 Area 人工完成。 */

import { Box, Button, Chip, CircularProgress, Divider, IconButton, Paper, TextField, Tooltip, Typography } from '@mui/material'
import { AutoAwesomeRounded, LayersRounded, MoreHorizRounded, PsychologyRounded, SendRounded, SmartToyRounded } from '@mui/icons-material'
import { useAssistant } from '../../hooks/useAssistant'
import { useWorkspace } from '../../app/WorkspaceContext'
import { Stack } from '../common/Stack'
import { SystemContextDrawer } from './SystemContextDrawer'
import type { AgentResponseView } from '../../types'

function ActionButtons({ resp, onNavigateMutation, onNavigateProduction, onOpenChanges, onOpenProceed }: {
  resp: AgentResponseView
  onNavigateMutation: () => void
  onNavigateProduction: () => void
  onOpenChanges: () => void
  onOpenProceed: () => void
}) {
  if (resp.type === 'action_request') {
    // C-066 F5：Action 只进治理 UI——导航到制作交付（Approval 在 Area 内人工完成）
    return <Button size="small" variant="contained" onClick={onNavigateProduction} sx={{ bgcolor: '#626ed1', fontSize: 11.5 }}>Open Regeneration Approval</Button>
  }
  if (resp.type === 'modification_request') {
    // C-083：修改意图只进修改闭环——导航到修改管理（意图输入与批准都在那里完成）
    return <Button size="small" variant="contained" onClick={onNavigateMutation} sx={{ bgcolor: '#626ed1', fontSize: 11.5 }}>Open Modification Proposal</Button>
  }
  if (resp.type === 'explanation') {
    return <Stack direction="row" spacing={1}>
      <Button size="small" variant="outlined" onClick={onOpenChanges} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5 }}>View Impact</Button>
      <Button size="small" variant="outlined" onClick={onOpenProceed} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5 }}>View Plan</Button>
    </Stack>
  }
  return null
}

export function AssistantPanel() {
  const assistant = useAssistant()
  const { busy } = useWorkspace()
  const { chat, chatInput, setChatInput, sendMessage, setDrawerOpen, drawerTab, setDrawerTab, viewModel, emitIntent } = assistant

  return <>
    <Box component="aside" aria-label="Assistant 面板" sx={{ display: { xs: 'none', lg: 'flex' }, width: 300, flexShrink: 0, flexDirection: 'column', bgcolor: 'rgba(255,255,255,.72)', borderLeft: '1px solid #e8eaf1', minHeight: 0 }}>
      <Paper variant="outlined" sx={{ m: 1.4, mb: 0, p: 1.8, borderRadius: 3, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.86)', display: 'flex', flexDirection: 'column', gap: 1.4, flex: 1, minHeight: 0 }}>
        <Stack direction="row" spacing={1} alignItems="center">
          <Box sx={{ width: 30, height: 30, borderRadius: 1.8, bgcolor: '#eef0ff', color: '#626ed1', display: 'grid', placeItems: 'center' }}><SmartToyRounded sx={{ fontSize: 17 }} /></Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography sx={{ fontSize: 14, fontWeight: 800 }}>Assistant</Typography>
            <Typography variant="caption" color="text.secondary">唯一 AI 入口——只建议，由你确认后生效。</Typography>
          </Box>
          <Tooltip title="System Context · 查看依据">
            <IconButton size="small" onClick={() => setDrawerOpen(true)} sx={{ color: '#8a91a0' }}><MoreHorizRounded /></IconButton>
          </Tooltip>
        </Stack>

        {/* 三动作（Why? / What changes? / Proceed?——C-076 冻结） */}
        <Stack direction="column" spacing={.7}>
          <Button size="small" fullWidth variant="outlined" startIcon={busy === 'explain' ? <CircularProgress size={12} color="inherit" /> : <PsychologyRounded />} onClick={() => assistant.runExplanation()} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'explain' ? '解释中…' : 'Why? · 查看原因'}</Button>
          <Button size="small" fullWidth variant="outlined" startIcon={busy === 'impact' ? <CircularProgress size={12} color="inherit" /> : <AutoAwesomeRounded />} onClick={assistant.openChanges} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'impact' ? '分析中…' : 'What changes? · 查看影响'}</Button>
          <Button size="small" fullWidth variant="outlined" startIcon={busy === 'plan' ? <CircularProgress size={12} color="inherit" /> : <LayersRounded />} onClick={assistant.openProceed} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', justifyContent: 'flex-start' }}>{busy === 'plan' ? '规划中…' : 'Proceed? · 进入审批'}</Button>
        </Stack>

        <Divider />

        {/* Chat——无状态（M8-03：关闭即丢）；action 按钮只导航 */}
        <Stack spacing={1} sx={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
          {chat.length === 0 && <Typography variant="body2" color="text.secondary">询问生产状态（"当前什么状态？"）或解释（"为什么最终视频需要重新生成？"）——动作请求只进入对应 Area 的确认流程。</Typography>}
          {chat.map((m, i) => (
            <Paper key={i} variant="outlined" sx={{ p: 1.4, borderRadius: 2.5, borderColor: m.role === 'user' ? '#dfe3ff' : '#e9ebf2', bgcolor: m.role === 'user' ? '#f4f5ff' : '#fbfcff', alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '92%' }}>
              <Stack direction="row" spacing={.8} alignItems="center" sx={{ mb: .4 }}>
                <Chip size="small" label={m.role === 'user' ? 'User' : `Assistant${m.resp ? ` · ${m.resp.type}` : ''}`} sx={{ bgcolor: m.role === 'user' ? '#eef0ff' : '#f3f5f8', color: m.role === 'user' ? '#5264c8' : '#6b7280', fontWeight: 700, fontSize: 10 }} />
              </Stack>
              <Typography variant="body2" sx={{ fontSize: 12.5, whiteSpace: 'pre-wrap', color: '#3f4659' }}>{m.content}</Typography>
              {m.resp?.related_refs && m.resp.related_refs.length > 0 && <Stack direction="row" spacing={.6} flexWrap="wrap" useFlexGap sx={{ mt: .8 }}>
                {m.resp.related_refs.map((r, j) => <Chip key={j} size="small" label={`${r.source} · ${r.ref}`} sx={{ bgcolor: '#eef0ff', color: '#5264c8', fontWeight: 700, fontSize: 9.5 }} />)}
              </Stack>}
              {m.resp && <Box sx={{ mt: 1 }}><ActionButtons resp={m.resp} onNavigateMutation={() => emitIntent({ type: 'mutation_request', payload: { text: m.content } })} onNavigateProduction={() => emitIntent({ type: 'navigate_review', payload: { area: 'production' } })} onOpenChanges={assistant.openChanges} onOpenProceed={assistant.openProceed} /></Box>}
            </Paper>
          ))}
          {busy === 'chat' && <Typography variant="caption" color="text.secondary">思考中…</Typography>}
        </Stack>

        <Stack direction="row" spacing={1}>
          <TextField size="small" fullWidth value={chatInput} onChange={(e) => setChatInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') sendMessage() }} placeholder="询问生产状态 / 为什么需要重新生成？…" sx={{ '& .MuiOutlinedInput-root': { borderRadius: 2.5 } }} />
          <Button variant="contained" startIcon={busy === 'chat' ? <CircularProgress size={13} color="inherit" /> : <SendRounded />} onClick={sendMessage} disabled={busy !== null || !chatInput.trim()} sx={{ bgcolor: '#626ed1' }}>发送</Button>
        </Stack>
      </Paper>
    </Box>
    <SystemContextDrawer viewModel={viewModel} open={assistant.drawerOpen} onClose={() => setDrawerOpen(false)} busy={busy} tab={drawerTab} setTab={setDrawerTab} onExplain={() => assistant.runExplanation()} onImpact={assistant.runImpact} onPlan={assistant.openProceed} onNavigateMutation={() => emitIntent({ type: 'mutation_request', payload: { text: '查看待修改提案' } })} onNavigateProduction={() => emitIntent({ type: 'navigate_review', payload: { area: 'production' } })} />
  </>
}
