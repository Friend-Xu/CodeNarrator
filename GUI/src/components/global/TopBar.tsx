/** GUI Refactor Step 1：Top Bar（从 App.tsx header 提取）。
 * 内容：Logo（→工作台）/ 项目切换 / 导入（Step 2 补全：ImportProjectDialog）/ 通知 / 头像。 */

import { Avatar, Box, Button, Divider, IconButton, Menu, MenuItem, Typography } from '@mui/material'
import { ArrowDropDownRounded, FileOpenRounded, NotificationsNoneRounded, PlayArrowRounded } from '@mui/icons-material'
import { useState } from 'react'
import { Stack } from '../common/Stack'

export function TopBar({ project, projects, onSwitchProject, onCreateProject, onNotify }: {
  project: string
  projects: { name: string; workspace_path: string }[]
  onSwitchProject: (path: string, name: string) => void
  onCreateProject: () => void
  onNotify?: () => void
}) {
  const [projectAnchor, setProjectAnchor] = useState<HTMLElement | null>(null)
  return <Box component="header" sx={{ height: 66, px: { xs: 2, md: 4 }, display: 'flex', alignItems: 'center', justifyContent: 'space-between', bgcolor: 'rgba(255,255,255,.86)', borderBottom: '1px solid #e9ebf2', backdropFilter: 'blur(16px)', flexShrink: 0 }}>
    <Stack direction="row" spacing={{ xs: 1.5, md: 4 }} alignItems="center">
      <Stack direction="row" spacing={1.1} alignItems="center">
        <Box sx={{ width: 29, height: 29, borderRadius: 2, bgcolor: '#6366f1', color: 'white', display: 'grid', placeItems: 'center' }}><PlayArrowRounded sx={{ fontSize: 18 }} /></Box>
        <Typography sx={{ fontWeight: 900, letterSpacing: -.5, fontSize: { xs: 14, md: 16 } }}>CodeNarrator</Typography>
      </Stack>
      <Divider orientation="vertical" flexItem sx={{ display: { xs: 'none', md: 'block' }, height: 27 }} />
      <Button endIcon={<ArrowDropDownRounded />} onClick={(event) => setProjectAnchor(event.currentTarget)} sx={{ color: '#555e72', fontWeight: 700, textTransform: 'none', minWidth: 0, maxWidth: { xs: 170, md: 'none' }, overflow: 'hidden', whiteSpace: 'nowrap' }}>{project}</Button>
      <Menu anchorEl={projectAnchor} open={Boolean(projectAnchor)} onClose={() => setProjectAnchor(null)}>
        {projects.map((p) => <MenuItem key={p.workspace_path} onClick={() => { setProjectAnchor(null); onSwitchProject(p.workspace_path, p.name) }}>{p.name}</MenuItem>)}
        <Divider sx={{ my: .5 }} />
        <MenuItem onClick={() => { setProjectAnchor(null); onCreateProject() }}><strong>＋</strong>&nbsp; 新建项目</MenuItem>
      </Menu>
    </Stack>
    <Stack direction="row" spacing={1.2} alignItems="center">
      <Button variant="contained" startIcon={<FileOpenRounded />} onClick={onCreateProject} sx={{ bgcolor: '#626ed1', textTransform: 'none', fontWeight: 700, boxShadow: 'none', '&:hover': { bgcolor: '#5264c8' } }}>导入</Button>
      <IconButton size="small" onClick={onNotify} sx={{ color: '#82899a' }}><NotificationsNoneRounded /></IconButton>
      <Avatar sx={{ width: 32, height: 32, bgcolor: '#252a3c', fontSize: 12, fontWeight: 800 }}>L</Avatar>
    </Stack>
  </Box>
}
