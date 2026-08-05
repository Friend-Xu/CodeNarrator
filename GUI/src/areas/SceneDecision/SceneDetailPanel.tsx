/** GUI Refactor Step 4：SceneDetailPanel——场景详情（决策空间）。
 * 边界冻结：Accept 只改变 Scene Decision 状态；无 Timeline 编辑；
 * 音频试听默认折叠（不铺平）。 */

import { Box, Button, Chip, CircularProgress, Collapse, Paper, Typography } from '@mui/material'
import {
  CheckRounded, GraphicEqRounded, InfoRounded, VideoCameraBackRounded, VisibilityRounded,
} from '@mui/icons-material'
import { useState } from 'react'
import { sceneTypeLabels } from '../../components/common/labels'
import { Stack } from '../../components/common/Stack'
import { useWorkspace } from '../../app/WorkspaceContext'

export function SceneDetailPanel({ step, pending, audio, acceptProposal }: {
  step: { step_id: string; title: string; type: string; scene: { confirmed: boolean; type: string; purpose: string } | null } | null
  pending: { proposal_id: string } | null
  audio: { chapter_id: string; audio_artifact: string; duration: number } | null
  acceptProposal: (proposalId: string, stepId: string) => Promise<void>
}) {
  const { projection: proj, busy } = useWorkspace()
  const [tab, setTab] = useState<'visual' | 'voice' | 'status'>('visual')
  const [audioOpen, setAudioOpen] = useState(false)
  const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

  if (!step) {
    return <Paper variant="outlined" sx={{ p: 3, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', height: '100%', display: 'grid', placeItems: 'center' }}>
      <Stack direction="row" spacing={1} alignItems="center"><InfoRounded sx={{ color: '#9aa1b1' }} /><Typography variant="body2" color="text.secondary">选择左侧场景查看详情——这里是决策空间。</Typography></Stack>
    </Paper>
  }

  const vd = proj?.preset?.voice_direction
  const vis = proj?.preset?.visual_direction
  const plabel = (field: string, value: string | boolean | undefined) => {
    const maps: Record<string, Record<string, string>> = {
      voice_style: { warm: '亲切温暖', clear: '清晰专业', calm: '沉稳舒缓', energetic: '活力充沛' },
      voice_speed: { slow: '慢速', medium: '中速', fast: '快速' },
      voice_emotion: { neutral: '平静', calm: '沉稳', excited: '有感染力' },
      illustration_style: { diagram: '图示', screenshot: '截图', flow: '流程图', abstract: '抽象' },
    }
    return value === undefined ? '—' : maps[field]?.[String(value)] ?? String(value)
  }

  const tabs = [
    { key: 'visual' as const, label: '视觉' },
    { key: 'voice' as const, label: '配音' },
    { key: 'status' as const, label: '状态' },
  ]

  return <Paper variant="outlined" sx={{ borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', overflow: 'hidden' }}>
    <Box sx={{ px: 2.2, py: 1.6, borderBottom: '1px solid #eef0f5' }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontWeight: 800, fontSize: 14 }}>{step.step_id} · {step.title}</Typography>
          <Typography variant="caption" color="text.secondary">场景 · {sceneTypeLabels[step.type] ?? step.type}</Typography>
        </Box>
        {pending && <Button size="small" variant="contained" startIcon={busy === 'sceneAcc' ? <CircularProgress size={12} color="inherit" /> : <CheckRounded />} onClick={() => acceptProposal(pending.proposal_id, step.step_id)} disabled={busy !== null} sx={{ bgcolor: '#16845b', flexShrink: 0 }}>{busy === 'sceneAcc' ? '确认中…' : 'Accept'}</Button>}
      </Stack>
    </Box>
    <Box sx={{ px: 2.2, pt: 1.4, display: 'flex', gap: .8 }}>
      {tabs.map((t) => <Button key={t.key} size="small" onClick={() => setTab(t.key)} sx={{ borderRadius: 2, px: 1.4, py: .5, fontSize: 12, fontWeight: 800, color: tab === t.key ? '#4e5ac3' : '#7c8496', bgcolor: tab === t.key ? '#eef0ff' : 'transparent', minWidth: 0 }}>{t.label}</Button>)}
    </Box>
    <Box sx={{ px: 2.2, py: 1.8, minHeight: 180 }}>
      {tab === 'visual' && <Stack spacing={1.2}>
        <Typography variant="body2" sx={{ lineHeight: 1.6, color: '#4d5468' }}>{step.scene?.purpose ?? '场景尚未生成——确认提案后此处显示场景意图。'}</Typography>
        <Typography variant="caption" color="text.secondary">画面意图：{step.scene?.type ? `${sceneTypeLabels[step.scene.type] ?? step.scene.type}${vis?.illustration_style ? ` · ${plabel('illustration_style', vis.illustration_style)}` : ''}` : '—'}</Typography>
        <Stack direction="row" spacing={.8} alignItems="center"><VideoCameraBackRounded sx={{ fontSize: 14, color: '#8a91a0' }} /><Typography variant="caption" color="text.secondary">场景内容由 AI 产候选、人工确认——此处无直接生成。</Typography></Stack>
      </Stack>}
      {tab === 'voice' && <Stack spacing={1.2}>
        <Typography variant="body2" sx={{ color: '#4d5468', fontSize: 13 }}>Voice：{vd?.style ? `${plabel('voice_style', vd.style)}${vd.speed ? ` · ${plabel('voice_speed', vd.speed)}` : ''}${vd.emotion ? ` · ${plabel('voice_emotion', vd.emotion)}` : ''}` : '—'}</Typography>
        <Button size="small" variant="outlined" startIcon={<GraphicEqRounded />} onClick={() => setAudioOpen((v) => !v)} disabled={!audio} sx={{ alignSelf: 'flex-start', borderColor: '#dfe2f2', color: '#626ed1' }}>{audio ? (audioOpen ? '收起试听' : '试听章节音频') : '音频在生产链生成后可用'}</Button>
        <Collapse in={audioOpen}>
          {audio && <Box sx={{ mt: .5, borderRadius: 2.5, bgcolor: '#f4f6fb', p: 1.5 }}>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: .6 }}>{audio.chapter_id} · {audio.duration.toFixed(1)}s（章节级试听）</Typography>
            <audio controls preload="none" src={`${BACKEND}/api/media/${audio.audio_artifact}`} style={{ width: '100%', height: 32 }} />
          </Box>}
        </Collapse>
      </Stack>}
      {tab === 'status' && <Stack spacing={1.2}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
          {pending
            ? <Chip size="small" label="Pending Review" sx={{ bgcolor: '#fff7e8', color: '#b56b11', fontWeight: 700, fontSize: 11 }} />
            : step.scene?.confirmed
              ? <Chip size="small" label="Accepted" sx={{ bgcolor: '#eaf8f1', color: '#16845b', fontWeight: 700, fontSize: 11 }} />
              : <Chip size="small" label="未生成" sx={{ bgcolor: '#f3f5f8', color: '#8a91a0', fontWeight: 700, fontSize: 11 }} />}
          {step.scene?.confirmed && <Typography variant="caption" color="text.secondary">scene 资产已创建（Human Decision → Artifact Version）</Typography>}
          {pending && <Typography variant="caption" color="text.secondary">等待人工确认——Accept 只更新 Scene Decision，不启动生产</Typography>}
        </Stack>
        {pending && <Stack direction="row" spacing={.8} alignItems="center"><VisibilityRounded sx={{ fontSize: 14, color: '#8a91a0' }} /><Typography variant="caption" color="text.secondary">确认后进入生产链就绪状态（由工作台推荐「开始制作」）。</Typography></Stack>}
      </Stack>}
    </Box>
  </Paper>
}
