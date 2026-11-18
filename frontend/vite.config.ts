/// <reference types="vitest/config" />
import fs from 'node:fs'
import path from 'node:path'
import react from '@vitejs/plugin-react'
import { type Plugin, defineConfig } from 'vite'

const backend = process.env.JOBPREP_BACKEND_URL ?? 'http://127.0.0.1:8000'

// The whiteboard's hand-drawn fonts are served from our own origin (the CSP blocks CDNs).
// Xiaolai (CJK, ~12 MB) is left out: Chinese/Japanese text falls back to a system font.
const FONTS_DIR = path.resolve(__dirname, 'node_modules/@excalidraw/excalidraw/dist/prod/fonts')
const FONTS_URL = '/excalidraw-assets/fonts/'
const SKIP_FONTS = new Set(['Xiaolai'])

function fontFiles(): string[] {
  if (!fs.existsSync(FONTS_DIR)) return []
  return fs
    .readdirSync(FONTS_DIR, { recursive: true, withFileTypes: true })
    .filter((d) => d.isFile())
    .map((d) => path.relative(FONTS_DIR, path.join(d.parentPath, d.name)).split(path.sep).join('/'))
    .filter((rel) => !SKIP_FONTS.has(rel.split('/')[0]))
}

function excalidrawFonts(): Plugin {
  return {
    name: 'excalidraw-fonts',
    configureServer(server) {
      server.middlewares.use(FONTS_URL, (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? '').split('?')[0]).replace(/^\/+/, '')
        const file = path.resolve(FONTS_DIR, rel)
        if (!file.startsWith(FONTS_DIR + path.sep) || !fs.existsSync(file)) return next()
        res.setHeader('Content-Type', 'font/woff2')
        fs.createReadStream(file).pipe(res)
      })
    },
    generateBundle() {
      for (const rel of fontFiles()) {
        this.emitFile({
          type: 'asset',
          fileName: `excalidraw-assets/fonts/${rel}`,
          source: fs.readFileSync(path.join(FONTS_DIR, rel)),
        })
      }
    },
  }
}

export default defineConfig({
  plugins: [react(), excalidrawFonts()],
  build: {
    // CodeMirror and the whiteboard are lazy-loaded, only for the interviews that use them.
    chunkSizeWarningLimit: 2500,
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
