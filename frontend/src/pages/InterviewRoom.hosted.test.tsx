import { act, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AccountContext } from '../account'
import { InterviewRoom } from './InterviewRoom'

const recorder = vi.hoisted(() => ({
  events: null as null | {
    onSegment: (b: Blob, i: number, last: boolean) => void
    onDone: (b: Blob) => void
  },
}))
vi.mock('../voice/useRecorder', () => ({
  useRecorder: (_mode: string, events: typeof recorder.events) => {
    recorder.events = events
    return { state: 'idle', level: 0, start: async () => {}, stop: () => {}, cancel: () => {} }
  },
}))
const engine = vi.hoisted(() => ({
  load: vi.fn(async () => {}),
  speak: vi.fn(async () => new Blob(['wav'])),
  transcribe: vi.fn(async () => 'I sharded the queue by tenant'),
}))
vi.mock('../voice/browser/engine', () => ({
  browserVoice: engine,
  browserVoiceDownloaded: async () => true,
  browserVoiceSupported: () => true,
}))

/** One spoken answer: its only piece (also the last), then the whole recording. */
function speakAnswer() {
  const audio = new Blob(['x'], { type: 'audio/webm' })
  recorder.events?.onSegment(audio, 0, true)
  recorder.events?.onDone(audio)
}

class FakeSocket {
  static last: FakeSocket
  sent: Record<string, unknown>[] = []
  onmessage: ((ev: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  constructor() {
    FakeSocket.last = this
  }
  send(data: string) {
    this.sent.push(JSON.parse(data))
  }
  close() {}
  emit(msg: object) {
    act(() => this.onmessage?.({ data: JSON.stringify(msg) }))
  }
}

const IV = {
  id: 'iv1', job_id: 'j1', company: 'Acme', role_title: 'SWE', type: 'behavioral',
  difficulty: 'easy', planned_minutes: 15, status: 'live', record_audio: false, cost_usd: 0,
  started_at: null, ended_at: null, created_at: '2026-11-18T00:00:00Z',
}  // prettier-ignore

describe('InterviewRoom (hosted: browser voice)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal('WebSocket', FakeSocket)
  })

  it('transcribes in the browser and never uploads the recording', async () => {
    const paths: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const path = new URL(String(input), 'http://x').pathname
      paths.push(path)
      const body = path === '/api/settings/voice'
        ? { voice: 'bm_george', speech_speed: 1.1, stt_mode: 'push_to_talk',
            record_audio_default: false, review_transcript: false }
        : {}  // prettier-ignore
      return new Response(JSON.stringify(body))
    })
    const me = { mode: 'hosted' as const, signup_open: true, user: null }
    render(
      <AccountContext.Provider value={{ me, setMe: () => {} }}>
        <MemoryRouter initialEntries={['/interviews/iv1']}>
          <Routes>
            <Route path="/interviews/:id" element={<InterviewRoom />} />
          </Routes>
        </MemoryRouter>
      </AccountContext.Provider>,
    )
    const ws = FakeSocket.last
    ws.emit({ type: 'history', interview: IV, clock: null,
              turns: [{ seq: 0, speaker: 'interviewer', text: 'Hi', created_at: IV.created_at }] })  // prettier-ignore
    expect(await screen.findByTestId('voice-bar')).toBeInTheDocument()
    expect(engine.load).toHaveBeenCalled() // warmed up from the cache
    // Let React run the effects from "voice on" (they update what the socket handler reads)
    // before the interviewer's first sentence arrives; slow CI runners otherwise race here.
    await act(async () => {})

    // The interviewer's sentences are spoken with the user's chosen voice.
    ws.emit({ type: 'sentence', text: 'Tell me about scaling.' })
    await vi.waitFor(() =>
      expect(engine.speak).toHaveBeenCalledWith(
        'Tell me about scaling.',
        { voice: 'bm_george', speed: 1.1 },
        expect.anything(),
      ),
    )

    await act(async () => speakAnswer())
    expect(engine.transcribe).toHaveBeenCalledOnce()
    expect(ws.sent.at(-1)).toMatchObject({ type: 'answer', text: 'I sharded the queue by tenant', audio_ref: null })
    expect(paths.some((p) => p.includes('transcribe') || p.startsWith('/api/voice/'))).toBe(false)
  })
})
