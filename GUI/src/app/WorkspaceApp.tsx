/** GUI Refactor Step 1-2 + 8B-1：WorkspaceApp（新根壳）。
 * Global Shell：TopBar + WorkspaceStatusBar + Main（AreaNavigation + Router）
 * + AssistantPanel（常驻 C-076）+ ActivityStream（底部条）。
 * 8D：legacy（ScriptWorkspaceView / App.tsx）已删除——本文件是唯一运行路径入口。 */

import { Box } from '@mui/material'
import { TopBar } from '../components/global/TopBar'
import { AssistantPanel } from '../components/global/AssistantPanel'
import { ActivityStream } from '../components/global/ActivityStream'
import { AreaNavigation } from '../components/navigation/AreaNavigation'
import { WorkspaceStatusBar } from '../components/global/WorkspaceStatusBar'
import { deriveProgress } from '../../progress'
import { WorkspaceProvider, useWorkspace } from './WorkspaceContext'
import { WorkspaceRouter } from './WorkspaceRouter'

function Shell() {
  const { emitActivity, activityEvents, projection } = useWorkspace()
  const projectName = projection?.generation_context?.input_source ?? '当前项目'

  return <Box sx={{ height: '100vh', display: 'flex', flexDirection: 'column', bgcolor: '#f8f9fc', color: '#242938', overflow: 'hidden' }}>
    <TopBar project={projectName} projects={[]} onSwitchProject={() => {}} onCreateProject={() => {}} onNotify={() => emitActivity('通知查看已打开')} />
    {projection?.exists && <WorkspaceStatusBar summary={deriveProgress(projection)} />}
    <Box sx={{ flex: 1, minHeight: 0, display: 'flex' }}>
      <AreaNavigation />
      <Box sx={{ flex: 1, minWidth: 0, overflowY: 'auto', px: { xs: 2.2, md: 3.2 }, py: 2.6 }}>
        <Box sx={{ p: { xs: 2.2, md: 3.5 }, minWidth: 0 }}>
          <WorkspaceRouter />
        </Box>
      </Box>
      {/* Assistant 常驻（C-076 ②：唯一 AI 入口；Compact 收缩——lg 以下隐藏，⋮ 入口经 Chat 区域） */}
      <AssistantPanel />
    </Box>
    <ActivityStream activities={activityEvents} />
  </Box>
}

export default function WorkspaceApp() {
  return <WorkspaceProvider>
    <Shell />
  </WorkspaceProvider>
}
