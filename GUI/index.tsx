import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { CssBaseline, ThemeProvider } from '@mui/material'
// GUI Refactor Step 1：入口切换——App.tsx 保留为 legacy container（Step 8 移除）
import WorkspaceApp from './src/app/WorkspaceApp'
import theme from './theme'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <WorkspaceApp />
    </ThemeProvider>
  </StrictMode>,
)
