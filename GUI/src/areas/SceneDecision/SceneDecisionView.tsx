/** GUI Refactor Step 4：SceneDecisionView（场景管理）——Master List + Detail Panel。
 * Owns：场景提案确认 / 场景卡表格 / 详情面板（视觉/配音/状态 + 试听）。
 * Forbidden：Edit Timeline / Start Render / Modify Script。 */

import { Box, Button, CircularProgress, Typography } from '@mui/material'
import { VideoCameraBackRounded } from '@mui/icons-material'
import { useSceneDecision } from '../../hooks/useSceneDecision'
import { SectionHeading } from '../../components/common/SectionHeading'
import { SceneTable } from './SceneTable'
import { SceneDetailPanel } from './SceneDetailPanel'
import { useWorkspace } from '../../app/WorkspaceContext'

export function SceneDecisionView() {
  const {
    chapters, chapterFilter, setChapterFilter, statusFilter, setStatusFilter,
    selectedStepId, setSelectedStepId, pendingByStep, selectedStep, selectedPending,
    selectedChapterAudio, allDone, generateProposals, acceptProposal,
  } = useSceneDecision()
  const { busy } = useWorkspace()

  const chapterOptions = [...new Set(chapters.map((ch) => ch.chapter_id))]

  return <Box>
    <SectionHeading eyebrow="Scene Decision · 02" title="场景管理" detail="这个视频由哪些场景组成？——提案确认后进入生产链（此处无 Timeline 编辑）" action={
      <Button size="small" variant="contained" startIcon={busy === 'sceneProp' ? <CircularProgress size={13} color="inherit" /> : <VideoCameraBackRounded />} onClick={generateProposals} disabled={busy !== null || !allDone} sx={{ bgcolor: '#626ed1' }}>{busy === 'sceneProp' ? '生成中…' : '生成场景提案'}</Button>
    } />
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(320px, .8fr)' }, gap: 2, alignItems: 'start' }}>
      <SceneTable
        chapters={chapters}
        chapterOptions={chapterOptions}
        chapterFilter={chapterFilter}
        setChapterFilter={setChapterFilter}
        statusFilter={statusFilter}
        setStatusFilter={setStatusFilter}
        selectedStepId={selectedStepId}
        setSelectedStepId={setSelectedStepId}
        pendingByStep={pendingByStep}
      />
      <SceneDetailPanel
        step={selectedStep}
        pending={selectedPending}
        audio={selectedChapterAudio}
        acceptProposal={acceptProposal}
      />
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>场景决策 ≠ Timeline 变更——场景确认只决定"怎么呈现"，生产执行在制作交付。</Typography>
  </Box>
}
