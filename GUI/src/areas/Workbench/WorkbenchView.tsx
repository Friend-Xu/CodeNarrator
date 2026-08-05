/** GUI Refactor Step 3：Workbench（项目工作台）——Pending Action Aggregation。
 * Owns（Workbench Contract）：progressProjection / pendingActions / nextStep
 * Recommendation / projectIdentity。
 * Forbidden：处理 Pending、生产控制、内容编辑——只做 Attention Routing。 */

import { Box, Button, Chip, Paper, Typography } from '@mui/material'
import {
  CheckRounded, ErrorOutlineRounded, GraphicEqRounded, PlayArrowRounded,
} from '@mui/icons-material'
import { useWorkspace, type AreaId } from '../../app/WorkspaceContext'
import { deriveProgress } from '../../../progress'
import { WorkspaceStatusBar } from '../../components/global/WorkspaceStatusBar'
import { Stack } from '../../components/common/Stack'
import { SectionHeading } from '../../components/common/SectionHeading'
import { PendingActions } from './PendingActions'
import { ProjectIdentity } from './ProjectIdentity'

const STEPS = [
  { key: 'repository', label: 'Repository' },
  { key: 'story', label: 'Story' },
  { key: 'scenes', label: 'Scenes' },
  { key: 'production', label: 'Production' },
  { key: 'final', label: 'Final' },
] as const

export function WorkbenchView() {
  const { projection: proj, navigateArea } = useWorkspace()
  const exists = !!proj?.exists

  // 下一步推荐：Human Decision（确认/查看），非 System Action（不提供执行按钮）
  const nextAction: { label: string; area: AreaId; detail: string } | null = !exists ? null
    : (proj!.pending_scene_proposals ?? []).length > 0
      ? { label: '确认场景', area: 'scene', detail: `${proj!.pending_scene_proposals!.length} 个场景提案待处理` }
      : (proj!.pending_modifications ?? []).length > 0 || (proj!.corrections?.pending ?? []).length > 0
        ? { label: '查看修改提案', area: 'mutation', detail: '有修改提案/时间修正待批准' }
        : !proj!.scenes || proj!.scenes!.confirmed < proj!.scenes!.total
          ? { label: '确认剩余场景', area: 'scene', detail: `${proj!.scenes!.confirmed}/${proj!.scenes!.total} 已确认` }
          : !proj!.production.timeline.done
            ? { label: '开始制作', area: 'production', detail: '场景已全部确认——生产链就绪' }
            : !proj!.production.final.done
              ? { label: '生成最终视频', area: 'production', detail: '生产链完成——可出片' }
              : { label: '查看成品', area: 'production', detail: '最终产物就绪' }

  const currentIndex = nextAction
    ? ({ scene: 2, mutation: 2, production: 3 } as Record<AreaId, number>)[nextAction.area] ?? 2
    : 0

  return <Box>
    <SectionHeading eyebrow="Workspace · 01" title="项目工作台" detail="现在需要做什么？——Pending 聚合 + 下一步推荐（不在此处理任何待办）" />
    {exists && proj && <>
      <WorkspaceStatusBar summary={deriveProgress(proj)} />
      <PendingActions />

      <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)', mb: 2 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1.5}>
          <Box>
            <Typography sx={{ fontWeight: 800 }}>下一步推荐</Typography>
            {nextAction && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .3 }}>{nextAction.detail}</Typography>}
          </Box>
          {nextAction && <Button variant="contained" endIcon={<PlayArrowRounded />} onClick={() => navigateArea(nextAction!.area, { reason: 'user_navigation' })} sx={{ bgcolor: '#626ed1', flexShrink: 0 }}>{nextAction.label}</Button>}
        </Stack>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.5 }}>
          {STEPS.map((s, i) => {
            const ready = s.key === 'repository' ? true
              : s.key === 'story' ? true
                : s.key === 'scenes' ? (proj.scenes?.confirmed ?? 0) === (proj.scenes?.total ?? 0) && (proj.scenes?.total ?? 0) > 0
                  : s.key === 'production' ? !!proj.production.timeline.done
                    : !!proj.production.final.done
            return <Chip key={s.key} size="small" label={s.label} icon={ready ? <CheckRounded sx={{ fontSize: 13 }} /> : undefined} sx={{ bgcolor: ready ? '#eaf8f1' : i === currentIndex ? '#eef0ff' : '#f3f5f8', color: ready ? '#16845b' : i === currentIndex ? '#5264c8' : '#8a91a0', border: i === currentIndex ? '1px solid #c7cdf5' : 'none', fontWeight: 700, fontSize: 11 }} />
          })}
        </Stack>
      </Paper>

      <ProjectIdentity />
    </>}
    {!exists && <Paper variant="outlined" sx={{ p: 3, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.65)' }}>
      <Stack direction="row" spacing={1} alignItems="center"><ErrorOutlineRounded sx={{ color: '#626ed1' }} /><Typography sx={{ fontWeight: 800 }}>尚未创建项目</Typography></Stack>
      <Typography variant="body2" color="text.secondary" sx={{ mt: .6, lineHeight: 1.7 }}>通过顶部「导入」创建项目（GitHub 仓库 URL / 素材文件 + 创作方向预设）。</Typography>
    </Paper>}
    <Box sx={{ mt: 3, display: 'flex', gap: 1, alignItems: 'center' }}><GraphicEqRounded sx={{ color: '#9aa1b1', fontSize: 16 }} /><Typography variant="caption" color="text.secondary">工作台只回答"现在需要做什么"——不承载创作（Story 问题属故事蓝图，Scene 决策属场景管理）。</Typography></Box>
  </Box>
}
