import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const backendTarget = process.env.BACKEND_PROXY_TARGET ?? 'http://127.0.0.1:5049'
const pythonTarget = process.env.PYTHON_PROXY_TARGET ?? 'http://127.0.0.1:5000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    strictPort: false,
    proxy: {
      '/backend-api': {
        target: backendTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/backend-api/, '/api'),
      },
      '/python-api': {
        target: pythonTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/python-api/, '/api'),
      },
    },
  },
})
