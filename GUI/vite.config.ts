import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  define: { 'process.env': {} },
  // strictPort：CodeNarrator 端口契约固定 8006（GUI-Architecture v1 冻结）。
  // 端口被占时静默递增会让浏览器打开错误服务——此处冲突即失败，
  // 由 launcher 做身份化诊断（复用自有实例 / 报告外部占用者）。
  server: { port: 8006, strictPort: true },
});
