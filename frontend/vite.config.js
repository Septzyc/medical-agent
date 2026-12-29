import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: true,        // 同时监听 IPv4 与 IPv6：localhost 和 127.0.0.1 都能打开
    port: 5173,
    strictPort: true,  // 端口被占时直接报错，不悄悄换端口
    proxy: {
      // 开发期把 /api 转发给后端，避免跨域
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  }
})