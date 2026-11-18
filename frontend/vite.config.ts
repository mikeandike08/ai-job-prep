/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const backend = process.env.JOBPREP_BACKEND_URL ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  build: {
    // The CodeMirror chunk (~260 kB gzipped) is lazy-loaded for coding interviews only.
    chunkSizeWarningLimit: 800,
  },
  server: {
    // The FastAPI backend serves /api; the dev server proxies to it.
    proxy: { '/api': { target: backend, ws: true } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
