/** GUI Refactor Step 7：DirectionSummary——创作方向（Preset 参数投影，只读摘要）。
 * 入口：[调整方向] → Intent Diff（决策确认在 NarrativeIntentView 的 Dialog）。 */

import { Box, Button, Paper, Typography } from '@mui/material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { StatusChip } from '../../components/common/StatusChip'
import { SCRIPT_GROUPS, plabel, presetFieldValue } from './presetLabels'

export function DirectionSummary({ onAdjust }: { onAdjust: () => void }) {
  const { projection: proj, busy } = useWorkspace()

  return <Paper variant="outlined" sx={{ p: 2.2, borderRadius: 3.5, borderColor: '#e5e8f0', bgcolor: 'rgba(255,255,255,.72)' }}>
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1.2, gap: 1, flexWrap: 'wrap' }}>
      <Box sx={{ minWidth: 0 }}>
        <Typography sx={{ fontWeight: 800, fontSize: 13.5 }}>创作方向 · {proj?.preset?.display.name ?? '—'}</Typography>
        {proj?.preset && <Box sx={{ mt: .5 }}><StatusChip label={`${proj.preset.source ?? ''} · v${proj.preset.preset_version ?? '?'}`} tone="info" /></Box>}
      </Box>
      <Button size="small" variant="outlined" onClick={onAdjust} disabled={busy !== null} sx={{ borderColor: '#dfe2f2', color: '#626ed1', fontSize: 11.5, flexShrink: 0 }}>调整方向</Button>
    </Box>
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.2 }}>卡片内容随创作方向自动派生——无需单独维护文案。</Typography>
    {SCRIPT_GROUPS.map(({ group, fields }) => (
      <Box key={group} sx={{ mb: 1.2 }}>
        <Typography sx={{ fontSize: 10.5, fontWeight: 800, color: '#9aa1b1', mb: .5 }}>{group}</Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(104px, 1fr))', gap: .7 }}>
          {fields.map(([field, label]) => {
            const value = presetFieldValue(proj?.preset, field)
            return <Paper key={field} variant="outlined" sx={{ px: 1.1, py: .8, borderRadius: 2, borderColor: '#e9ebf2', bgcolor: '#fafbfe' }}>
              <Typography sx={{ fontSize: 10, color: '#8a91a0', fontWeight: 700 }}>{label}</Typography>
              <Typography sx={{ fontSize: 12, fontWeight: 700, color: '#3f4659' }}>{value === null ? '—' : plabel(field, value)}</Typography>
            </Paper>
          })}
        </Box>
      </Box>
    ))}
    {!proj?.preset && <Typography variant="body2" color="text.secondary">无创作方向——创建工作区后此处投影预设参数。</Typography>}
  </Paper>
}
