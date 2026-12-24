import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      '/api': 'http://localhost:8010',
      '/n8n': { target: 'http://localhost:5678', rewrite: (p) => p.replace(/^\/n8n/, '') },
    },
  },
})
