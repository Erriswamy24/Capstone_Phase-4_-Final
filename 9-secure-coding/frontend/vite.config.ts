import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5179,
    strictPort: true,
    proxy: {
      '/devices': 'http://127.0.0.1:8009',
      '/analytics': 'http://127.0.0.1:8009',
      '/auth': 'http://127.0.0.1:8009',
    },
  },
})
