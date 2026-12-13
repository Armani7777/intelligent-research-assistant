import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// Same-origin API in development. changeOrigin stays false so Django sees the browser's Host
// and its CSRF Origin check passes without listing dev origins as trusted.
const backend = process.env.IRA_BACKEND_URL ?? 'http://127.0.0.1:8000'
const proxy = { '/api': { target: backend, changeOrigin: false }, '/health': { target: backend, changeOrigin: false } }

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: { proxy },
  preview: { proxy },
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
})
