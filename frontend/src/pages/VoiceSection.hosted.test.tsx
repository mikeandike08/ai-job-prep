import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AccountContext } from '../account'
import { VoiceSection } from './VoiceSection'

const engine = vi.hoisted(() => ({
  downloaded: false,
  load: vi.fn(async (onProgress?: (f: number) => void) => {
    onProgress?.(0.5)
  }),
  speak: vi.fn(async () => new Blob(['wav'], { type: 'audio/wav' })),
}))
vi.mock('../voice/browser/engine', () => ({
  DOWNLOAD_MB: 190,
  browserVoice: { load: engine.load, speak: engine.speak },
  browserVoiceDownloaded: async () => engine.downloaded,
  browserVoiceSupported: () => true,
}))

const SETTINGS = { voice: 'af_heart', speech_speed: 1, stt_mode: 'auto',
                   record_audio_default: false, review_transcript: false }  // prettier-ignore

function renderHosted() {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const path = new URL(String(input), 'http://x').pathname
    if (path.startsWith('/api/voice/')) throw new Error(`hosted must not call ${path}`)
    return new Response(JSON.stringify(SETTINGS))
  })
  const me = { mode: 'hosted' as const, signup_open: true, user: null }
  render(
    <AccountContext.Provider value={{ me, setMe: () => {} }}>
      <VoiceSection />
    </AccountContext.Provider>,
  )
}

describe('VoiceSection (hosted: voice runs in the browser)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    engine.load.mockClear()
    engine.downloaded = false
  })

  it('offers a one-time download, then the voice controls', async () => {
    renderHosted()
    expect(await screen.findByText(/downloads about 190 MB once/)).toBeInTheDocument()
    expect(screen.getByText(/recording is never uploaded/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Set up voice' }))
    expect(engine.load).toHaveBeenCalledOnce()
    expect(await screen.findByText('Voice ready in this browser')).toBeInTheDocument()
    // Kokoro's own voice list; no server-only "save recordings" option.
    expect(screen.getByRole('option', { name: /bm_george/ })).toBeInTheDocument()
    expect(screen.queryByText(/Save recordings/)).not.toBeInTheDocument()
  })

  it('previews with the browser engine once downloaded', async () => {
    engine.downloaded = true
    renderHosted()
    await userEvent.click(await screen.findByRole('button', { name: 'Preview voice' }))
    expect(engine.speak).toHaveBeenCalledWith(expect.stringContaining('interviewer'), {
      voice: 'af_heart',
      speed: 1,
    })
  })
})
