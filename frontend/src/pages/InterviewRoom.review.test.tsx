import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { InterviewRoom } from './InterviewRoom'

// Stand-in recorder: the test "speaks" by handing the room a finished answer.
const recorder = vi.hoisted(() => ({
  state: 'idle' as string,
  events: null as null | {
    onSegment: (b: Blob, i: number, last: boolean) => void
    onDone: (b: Blob) => void
  },
}))
vi.mock('../voice/useRecorder', () => ({
  useRecorder: (_mode: string, events: typeof recorder.events) => {
    recorder.events = events
    return { state: recorder.state, level: 0, start: async () => {}, stop: () => {}, cancel: () => {} }
  },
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
  id: 'iv1', job_id: 'j1', company: 'Acme', role_title: 'Backend Engineer', type: 'both',
  difficulty: 'medium', planned_minutes: 30, status: 'live', record_audio: true, cost_usd: 0,
  started_at: null, ended_at: null, created_at: '2026-11-18T00:00:00Z',
}

function setup(review: boolean) {
  vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
    const url = String(input)
    const body = url.endsWith('/api/voice/status')
      ? { tts_installed: true, tts_running: true, tts_managed: true, tts_detail: '',
          stt_downloaded: true, stt_model: 'small.en' }
      : url.endsWith('/api/settings/voice')
        ? { voice: 'af_heart', speech_speed: 1, stt_mode: 'push_to_talk',
            record_audio_default: false, review_transcript: review }
        : url.includes('/transcribe') // pieces: text only, nothing saved
          ? { text: 'I used Kafka for the event bus', audio_ref: null }
          : url.endsWith('/recording') // the whole answer, saved once
            ? { audio_ref: 'a1.webm' }
          : {}
    return Promise.resolve(new Response(JSON.stringify(body)))
  })  // prettier-ignore
  render(
    <MemoryRouter initialEntries={['/interviews/iv1']}>
      <Routes>
        <Route path="/interviews/:id" element={<InterviewRoom />} />
      </Routes>
    </MemoryRouter>,
  )
  const ws = FakeSocket.last
  ws.emit({
    type: 'history',
    interview: IV,
    turns: [{ seq: 0, speaker: 'interviewer', text: 'Why Kafka?', created_at: IV.created_at }],
    clock: null,
  })
  return ws
}

const speak = () => act(async () => speakAnswer())

describe('review spoken answers', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal('WebSocket', FakeSocket)
  })

  it('puts the transcript in the composer to edit, then sends it with the recording', async () => {
    const ws = setup(true)
    await screen.findByTestId('voice-bar')
    await speak()
    const box = await screen.findByLabelText('Your answer')
    expect(box).toHaveValue('I used Kafka for the event bus')
    expect(screen.getByText(/Here’s what I heard/)).toBeInTheDocument()
    expect(ws.sent.some((m) => m.type === 'answer')).toBe(false)

    await userEvent.clear(box)
    await userEvent.type(box, 'I used Kafka as the event bus')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    const answer = ws.sent.find((m) => m.type === 'answer')
    expect(answer).toMatchObject({ text: 'I used Kafka as the event bus', audio_ref: 'a1.webm' })
  })

  it('can throw the transcript away and record again', async () => {
    setup(true)
    await screen.findByTestId('voice-bar')
    await speak()
    await screen.findByLabelText('Your answer')
    await userEvent.click(screen.getByRole('button', { name: 'Record again' }))
    expect(screen.getByTestId('voice-bar')).toBeInTheDocument()
  })

  it('sends right away when review is off', async () => {
    const ws = setup(false)
    await screen.findByTestId('voice-bar')
    await speak()
    expect(ws.sent.find((m) => m.type === 'answer')).toMatchObject({
      text: 'I used Kafka for the event bus',
      audio_ref: 'a1.webm',
    })
  })
})

describe('transcribe while speaking', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal('WebSocket', FakeSocket)
  })

  it('shows words live, sends context with each piece, and saves the recording once', async () => {
    const calls: { url: string; previous: string | null }[] = []
    const pieces = ['I used Kafka', 'for the event bus.']
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const body = init?.body instanceof FormData ? init.body : null
      if (url.includes('/transcribe') || url.endsWith('/recording')) {
        calls.push({ url, previous: (body?.get('previous') as string) ?? null })
      }
      const json = url.endsWith('/api/voice/status')
        ? { tts_installed: true, tts_running: true, tts_managed: true, tts_detail: '',
            stt_downloaded: true, stt_model: 'small.en' }
        : url.endsWith('/api/settings/voice')
          ? { voice: 'af_heart', speech_speed: 1, stt_mode: 'push_to_talk',
              record_audio_default: false, review_transcript: false }
          : url.includes('/transcribe')
            ? { text: pieces.shift(), audio_ref: null }
            : url.endsWith('/recording')
              ? { audio_ref: 'whole.webm' }
              : {}
      return new Response(JSON.stringify(json))
    })  // prettier-ignore
    render(
      <MemoryRouter initialEntries={['/interviews/iv1']}>
        <Routes>
          <Route path="/interviews/:id" element={<InterviewRoom />} />
        </Routes>
      </MemoryRouter>,
    )
    const ws = FakeSocket.last
    ws.emit({ type: 'history', interview: IV, clock: null,
              turns: [{ seq: 0, speaker: 'interviewer', text: 'Why Kafka?', created_at: IV.created_at }] })  // prettier-ignore
    await screen.findByTestId('voice-bar')

    const audio = new Blob(['x'], { type: 'audio/webm' })
    recorder.state = 'recording'
    await act(async () => recorder.events?.onSegment(audio, 0, false))
    // While still talking: in the voice bar (and the stage captions)
    expect(await within(screen.getByTestId('voice-bar')).findByText('I used Kafka')).toBeInTheDocument()
    expect(ws.sent.some((m) => m.type === 'answer')).toBe(false)

    recorder.state = 'idle'
    await act(async () => {
      recorder.events?.onSegment(audio, 1, true)
      recorder.events?.onDone(audio)
    })
    await vi.waitFor(() =>
      expect(ws.sent.find((m) => m.type === 'answer')).toMatchObject({
        text: 'I used Kafka for the event bus.',
        audio_ref: 'whole.webm',
      }),
    )
    const transcribes = calls.filter((c) => c.url.includes('/transcribe'))
    expect(transcribes.map((c) => c.url.endsWith('?save=false'))).toEqual([true, true])
    expect(transcribes[1].previous).toBe('I used Kafka')
    expect(calls.filter((c) => c.url.endsWith('/recording'))).toHaveLength(1)
  })
})
