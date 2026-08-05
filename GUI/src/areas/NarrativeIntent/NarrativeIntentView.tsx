/** GUI Refactor Step 7：NarrativeIntentView（故事蓝图）——Narrative Intent Area。
 * Owns：创作方向 + 章节结构（Story Blueprint）+ Intent Consistency。
 * Forbidden：Scene Accept / Timeline Mutation / Production State / Render。 */

import { Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, Divider, Paper, Typography } from '@mui/material'
import { CheckRounded, ChevronRightRounded, TuneRounded } from '@mui/icons-material'
import { useNarrativeIntent } from '../../hooks/useNarrativeIntent'
import { SectionHeading } from '../../components/common/SectionHeading'
import { Stack } from '../../components/common/Stack'
import { useWorkspace } from '../../app/WorkspaceContext'
import { plabel } from './presetLabels'
import { DirectionSummary } from './DirectionSummary'
import { ChapterTree } from './ChapterTree'
import { IntentCheck } from './IntentCheck'

export function NarrativeIntentView() {
  const {
    presets, changeOpen, setChangeOpen, candidate, setCandidate,
    diffRows, openChange, applyPreset, regenerateCandidates,
  } = useNarrativeIntent()
  const { projection: proj, busy } = useWorkspace()

  return <Box>
    <SectionHeading eyebrow="Narrative Intent · 05" title="故事蓝图" detail="这段视频想讲什么？——创作方向 → 章节结构 → 口播意图（只读蓝图，变更走提案链路）" action={
      <Button size="small" variant="outlined" startIcon={<TuneRounded />} onClick={openChange} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>调整方向</Button>
    } />
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(340px, .85fr)' }, gap: 2, alignItems: 'start' }}>
      <ChapterTree />
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
        <DirectionSummary onAdjust={openChange} />
        <IntentCheck onRegenerate={regenerateCandidates} />
      </Box>
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>故事蓝图是意图视图——场景细节确认在场景管理，内容修改走修改管理的提案链路。</Typography>

    {/* 换预设对话框：选卡 → Intent Diff → Apply（意图决策确认——Old Intent vs New Intent） */}
    <Dialog open={changeOpen} onClose={() => { if (busy !== 'preset') setChangeOpen(false) }} fullWidth maxWidth="md">
      <DialogTitle>调整创作方向<Box component="span" sx={{ ml: 1, fontWeight: 400, fontSize: 12, color: '#8a91a0' }}>选择 → 预览意图差异 → Apply（重新生成脚本候选）</Box></DialogTitle>
      <DialogContent>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 1.2 }}>
          {presets.filter((p) => p.preset_id !== proj?.preset?.preset_id).map((p) => <Paper key={p.preset_id} variant="outlined" onClick={() => setCandidate(p)} sx={{ p: 1.6, borderRadius: 2.5, cursor: 'pointer', borderColor: candidate?.preset_id === p.preset_id ? '#8c96ed' : '#e5e8f0', bgcolor: candidate?.preset_id === p.preset_id ? '#f4f5ff' : '#fff', '&:hover': { borderColor: '#8c96ed' } }}>
            <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>{p.display.name}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .4 }}>{plabel('tone', p.narrative_direction.tone)} · {plabel('pacing', p.narrative_direction.pacing)} · {plabel('hook_strategy', p.narrative_direction.hook_strategy)}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{plabel('color_system', p.visual_direction.color_system)} · {plabel('layout', p.visual_direction.layout)} · {plabel('illustration_style', p.visual_direction.illustration_style)}</Typography>
          </Paper>)}
        </Box>
        {candidate && <>
          <Divider sx={{ my: 2 }} />
          <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>Intent Change：{proj?.preset?.display.name} → {candidate.display.name}</Typography>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>应用后将重新生成脚本候选（Plan Axes 重跑，源不变）——不修改 Timeline、不启动 Production。</Typography>
          {diffRows.length === 0 ? <Typography variant="body2" color="text.secondary">无字段差异。</Typography>
            : <Stack spacing={.6}>{diffRows.map((r, i) => <Stack key={i} direction="row" spacing={1.2} alignItems="center"><Typography variant="caption" sx={{ width: 44, color: '#8a91a0', fontWeight: 700 }}>{r.label}</Typography><Typography variant="caption" sx={{ width: 110, color: '#8a91a0', fontWeight: 700 }}>{r.field}</Typography><Typography variant="caption" sx={{ textDecoration: 'line-through', color: '#b56b11' }}>{r.from}</Typography><ChevronRightRounded sx={{ fontSize: 15, color: '#9aa1b1' }} /><Typography variant="caption" sx={{ color: '#16845b', fontWeight: 800 }}>{r.to}</Typography></Stack>)}</Stack>}
        </>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => { setChangeOpen(false); setCandidate(null) }} disabled={busy !== null}>取消</Button>
        <Button variant="contained" startIcon={busy === 'preset' ? <CircularProgress size={14} color="inherit" /> : <CheckRounded />} onClick={() => candidate && applyPreset(candidate.preset_id, candidate.display.name)} disabled={busy !== null || !candidate} sx={{ bgcolor: '#626ed1' }}>{busy === 'preset' ? '重跑中（LLM 约 10~30 秒）…' : 'Apply 并重新生成'}</Button>
      </DialogActions>
    </Dialog>
  </Box>
}
