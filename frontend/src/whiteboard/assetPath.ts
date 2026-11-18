// Imported first in main.tsx. Excalidraw reads this when its (lazy) chunk is evaluated, so
// setting it from the whiteboard module itself is too late. Fonts come from our origin (see
// vite.config), never a CDN.
declare global {
  interface Window {
    EXCALIDRAW_ASSET_PATH?: string | string[]
  }
}
window.EXCALIDRAW_ASSET_PATH = '/excalidraw-assets/'

// Excalidraw always appends an esm.sh copy of each font as a fallback. The CSP blocks it in the
// app (and Chrome logs an error per font, ~230 of them), and in dev, where there's no CSP, it
// would fetch from the CDN. Drop that fallback: the CJK font we don't ship falls back to a
// system font instead.
const CDN = /url\(https:\/\/esm\.sh\/@excalidraw\/[^)]*\)\s*(format\([^)]*\))?/g
const NativeFontFace = window.FontFace
if (NativeFontFace) {
  window.FontFace = class extends NativeFontFace {
    constructor(family: string, source: string | BufferSource, descriptors?: FontFaceDescriptors) {
      if (typeof source === 'string' && source.includes('esm.sh')) {
        const local = source
          .replace(CDN, '')
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean)
          .join(', ')
        source = local || 'local("sans-serif")'
      }
      super(family, source, descriptors)
    }
  } as typeof FontFace
}

export {}
