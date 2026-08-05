/** GUI Refactor Step 5：FinalOutput——最终产物展示（生成/预览内联/打开文件夹）。
 * 边界：只呈现 final_artifact 事实；Regenerate 文案语义（版本重建）。 */

import { Box, Button, CircularProgress, Paper, Typography } from '@mui/material'
import { FolderOpenRounded, PlayArrowRounded, VideoCameraBackRounded, VisibilityRounded } from '@mui/icons-material'
import { useWorkspace } from '../../app/WorkspaceContext'
import { StatusChip } from '../../components/common/StatusChip'
import { Stack } from '../../components/common/Stack'
import type { useProductionRuntime } from '../../hooks/useProductionRuntime'

export function FinalOutput({ rt }: { rt: ReturnType<typeof useProductionRuntime> }) {
  const { busy } = useWorkspace()
  const { finalReady, finalOut, finalInfo: fin, missingFirst, composeFinal, openFinalFolder, previewOpen, setPreviewOpen } = rt
  const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''
  if (!fin) return null

  const fmtDur = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

  return <Paper variant="outlined" sx={{ p: 2, borderRadius: 3, borderColor: finalReady ? '#cceedd' : fin.done ? '#f7dfac' : '#e9ebf2', bgcolor: finalReady ? '#f6fcf9' : fin.done ? '#fffaf0' : '#fafbfe' }}>
    <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} spacing={1.5}>
      <Stack direction="row" spacing={1.4} alignItems="center" sx={{ minWidth: 0 }}>
        <Box sx={{ width: 42, height: 42, borderRadius: 2.2, display: 'grid', placeItems: 'center', bgcolor: finalReady ? '#eaf8f1' : '#f3f5f8', color: finalReady ? '#16845b' : '#9aa1b1', flexShrink: 0 }}><PlayArrowRounded /></Box>
        <Box sx={{ minWidth: 0 }}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Typography sx={{ fontWeight: 800 }}>Final Output</Typography>
            {finalReady ? <StatusChip label="就绪" tone="success" /> : fin.done ? <StatusChip label="过期" tone="warning" /> : <StatusChip label="待生成" tone="neutral" />}
          </Stack>
          {finalReady ? <>
            <Typography variant="body2" sx={{ mt: .4, fontWeight: 700, fontSize: 13 }}>{finalOut?.artifact.split('/').pop()} · {fmtDur(fin.content?.duration ?? 0)} · timeline v{fin.content?.timeline_ref?.version ?? '?'}</Typography>
            <Typography variant="caption" color="text.secondary">{fin.content?.chapters?.length ?? 0} 章 · 生成于 {fin.updated_at ? new Date(fin.updated_at * 1000).toLocaleString() : '—'}</Typography>
          </> : fin.done
            ? <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>上游变化导致失效——基于当前版本重新制作。</Typography>
            : <Typography variant="body2" color="text.secondary" sx={{ mt: .4 }}>{missingFirst && missingFirst.key !== 'final' ? `生产链未完成：先完成「${missingFirst.label}」。` : '下一件需要处理：生成最终视频。'}</Typography>}
        </Box>
      </Stack>
      <Stack direction="row" spacing={1} sx={{ flexShrink: 0, flexWrap: 'wrap' }}>
        {finalReady && finalOut?.format === 'mp4' && <Button size="small" variant="outlined" startIcon={<VisibilityRounded />} onClick={() => setPreviewOpen(!previewOpen)} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>{previewOpen ? '收起预览' : 'Preview'}</Button>}
        {finalReady && <Button size="small" variant="outlined" startIcon={<FolderOpenRounded />} onClick={openFinalFolder} sx={{ borderColor: '#dfe2f2', color: '#626ed1' }}>Open Folder</Button>}
        <Button size="small" variant="contained" startIcon={busy === 'compose' ? <CircularProgress size={13} color="inherit" /> : <VideoCameraBackRounded />} onClick={composeFinal} disabled={busy !== null || (missingFirst !== undefined && missingFirst.key !== 'final')} sx={{ bgcolor: '#626ed1' }}>{busy === 'compose' ? '合成中…' : finalReady ? '基于当前版本重新制作' : '生成最终视频'}</Button>
      </Stack>
    </Stack>
    {previewOpen && finalOut?.format === 'mp4' && (
      <Box sx={{ mt: 1.5, borderRadius: 2.5, overflow: 'hidden', bgcolor: '#000' }}>
        <video controls autoPlay src={`${BACKEND}/api/media/${finalOut.artifact}`} style={{ width: '100%', maxHeight: '55vh', display: 'block' }} />
      </Box>
    )}
    {previewOpen && finalOut?.format !== 'mp4' && (
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>mock 产物不可预览——真实 mp4 由 ffmpeg provider 生成（CLI：script render-execute --provider ffmpeg && script compose --provider ffmpeg_concat）。</Typography>
    )}
  </Paper>
}
