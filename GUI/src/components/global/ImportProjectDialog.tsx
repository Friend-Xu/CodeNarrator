/** GUI Refactor Step 2 补全：ImportProjectDialog——项目导入入口。
 * 后端已就绪（POST /api/script/workspace + GET /api/script/presets），
 * 本组件是前端缺失接线（原 Step 2+ 占位）。来源二选一：GitHub URL / 素材文件 + 创作方向预设。 */

import { Alert, Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Tab, Tabs, TextField, Typography } from '@mui/material'
import { FileOpenRounded, LinkRounded, UploadFileRounded } from '@mui/icons-material'
import { useEffect, useRef, useState } from 'react'
import { Stack } from '../common/Stack'
import { useWorkspace } from '../../app/WorkspaceContext'

const BACKEND = (import.meta.env.VITE_BACKEND as string | undefined) ?? ''

type SourceMode = 'url' | 'file'

export function ImportProjectDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { refreshWorkspace, emitActivity, navigateArea } = useWorkspace()
  const [mode, setMode] = useState<SourceMode>('url')
  const [repoUrl, setRepoUrl] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [presets, setPresets] = useState<{ preset_id: string; display: { name: string } }[]>([])
  const [presetId, setPresetId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!open) return
    setError(null)
    setRepoUrl('')
    setFile(null)
    setPresetId('')
    setLoading(false)
    ;(async () => {
      try {
        const r = await fetch(`${BACKEND}/api/script/presets`)
        if (r.ok) setPresets((await r.json()).presets ?? [])
      } catch { /* presets 拉取失败不阻断——可自动选择 */ }
    })()
  }, [open])

  const canSubmit = !loading && (mode === 'url' ? repoUrl.trim().length > 0 : file !== null)

  const submit = async () => {
    if (!canSubmit) return
    setLoading(true)
    setError(null)
    const body = new FormData()
    if (mode === 'url') body.append('repo_url', repoUrl.trim())
    else if (file) body.append('file', file)
    if (presetId) body.append('preset', presetId)
    try {
      const r = await fetch(`${BACKEND}/api/script/workspace`, { method: 'POST', body })
      const data = await r.json().catch(() => null)
      if (!r.ok) {
        setError(data?.error ?? `导入失败（${r.status}）`)
        setLoading(false)
        return
      }
      setLoading(false)
      onClose()
      emitActivity('项目已创建')
      await refreshWorkspace()
      navigateArea('workbench')
    } catch {
      setError('无法连接后端——请确认服务已启动。')
      setLoading(false)
    }
  }

  return <Dialog open={open} onClose={loading ? undefined : onClose} fullWidth maxWidth="sm" slotProps={{ paper: { sx: { borderRadius: 3.5, p: 1 } } }}>
    <DialogTitle sx={{ fontWeight: 900, fontSize: 16 }}>导入项目</DialogTitle>
    <DialogContent>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.5 }}>创建新工作区并运行剧本管线（GitHub 仓库或素材文件作为源）。</Typography>
      <Tabs value={mode} onChange={(_e, v: SourceMode) => { setMode(v); setError(null) }} sx={{ mb: 1.6, '& .MuiTab-root': { textTransform: 'none', fontWeight: 700, fontSize: 13.5 } }}>
        <Tab value="url" icon={<LinkRounded sx={{ fontSize: 17 }} />} iconPosition="start" label="GitHub 仓库" />
        <Tab value="file" icon={<UploadFileRounded sx={{ fontSize: 17 }} />} iconPosition="start" label="素材文件" />
      </Tabs>
      {mode === 'url'
        ? <TextField fullWidth size="small" label="GitHub 仓库 URL" placeholder="https://github.com/owner/repo" value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} helperText="仅支持 https://github.com/owner/repo 形态——自动拉取 README 作为源素材" />
        : <Stack spacing={1}>
            <Button variant="outlined" component="label" startIcon={<FileOpenRounded />} sx={{ py: 2, borderColor: '#dfe2f2', color: '#626ed1', textTransform: 'none', borderRadius: 2.5 }}>
              选择素材文件
              <input ref={fileInput} type="file" hidden onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </Button>
            <Typography variant="caption" color="text.secondary">{file ? `已选择：${file.name}` : '支持 Markdown 等文本素材（作为源素材运行管线）'}</Typography>
          </Stack>}
      <TextField select fullWidth size="small" label="创作方向预设" value={presetId} onChange={(e) => setPresetId(e.target.value)} sx={{ mt: 1.8 }}>
        <MenuItem value="">自动选择</MenuItem>
        {presets.map((p) => <MenuItem key={p.preset_id} value={p.preset_id}>{p.display.name}</MenuItem>)}
      </TextField>
      {error && <Alert severity="error" sx={{ mt: 1.6, borderRadius: 2 }}>{error}</Alert>}
      {loading && <Box sx={{ mt: 1.6, display: 'flex', alignItems: 'center', gap: 1.2 }}><CircularProgress size={16} /><Typography variant="body2" color="text.secondary">管线运行中——请等待（首次运行可能较慢）。</Typography></Box>}
    </DialogContent>
    <DialogActions sx={{ px: 2.4, pb: 2 }}>
      <Button onClick={onClose} disabled={loading} sx={{ color: '#8a91a0', textTransform: 'none' }}>取消</Button>
      <Button variant="contained" onClick={submit} disabled={!canSubmit} startIcon={loading ? undefined : <FileOpenRounded />} sx={{ bgcolor: '#626ed1', textTransform: 'none' }}>创建项目</Button>
    </DialogActions>
  </Dialog>
}
