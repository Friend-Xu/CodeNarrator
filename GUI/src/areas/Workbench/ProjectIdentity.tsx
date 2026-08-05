/** GUI Refactor Step 3：ProjectIdentity——项目摘要（来源/类型/当前版本/创建时间）。
 * 边界：Workbench 只回答"现在是什么状态"，不回答"怎么讲"（创作方向属 Narrative
 * Intent）。投影无字段的值如实显示 "—"，不伪造。 */

import { Paper, Typography } from '@mui/material'
import { useWorkspace } from '../../app/WorkspaceContext'

export function ProjectIdentity() {
  const { projection: proj } = useWorkspace()
  if (!proj?.exists) return null
  const timelineDone = proj.production?.timeline?.done
  const currentVersion = timelineDone
    ? `Timeline v${proj.production.timeline.version}`
    : proj.production?.final?.done
      ? `Final v${proj.production.final.version}`
      : '未开始'

  return <Paper variant="outlined" sx={{ p: 2.4, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Typography sx={{ fontWeight: 800 }}>项目摘要</Typography>
    <Typography variant="body2" color="text.secondary" sx={{ mt: .8, lineHeight: 1.9 }}>
      来源：{proj.generation_context?.input_source ?? '—'}<br />
      类型：—<br />
      当前版本：{currentVersion}<br />
      创建时间：—
    </Typography>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: .8 }}>创作方向（怎么讲）属故事蓝图——此处只显示项目状态。</Typography>
  </Paper>
}
