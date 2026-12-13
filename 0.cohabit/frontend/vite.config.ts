import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    watch: {
      // 编辑器/工具常用「临时目录 + rename」写文件，Windows 上 watcher
      // 扫到这些目录会抛 EBUSY 直接把 dev server 带崩
      ignored: ['**/*.tmpdir/**', '**/*.tmp', '**/.tmp-*/**'],
    },
    // 临时：让 Cloudflare / serveo 之类的隧道域名也能访问开发服务器
    allowedHosts: ['.trycloudflare.com', '.serveousercontent.com', '.a.free.pinggy.link'],
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/admin': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/media': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
