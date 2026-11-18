import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { InterviewRoom } from './InterviewRoom'

// Stand-in recorder: the test "speaks" by calling the onAudio the room registered.
const recorder = vi.hoisted(() => ({ onAudio: null as ((b: Blob) => void) | null }))
vi.mock('../voice/useRecorder', () => ({
  useRecorder: (_mode: string, onAudio: (b: Blob) => void) => {
    recorder.onAudio = onAudio
    return { state: 'idle', level: 0, start: async () => {}, stop: () => {}, cancel: () => {} }
  },
}))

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
        : url.endsWith('/transcribe')
          ? { text: 'I used Kafka for the event bus', audio_ref: 'a1.webm' }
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

const speak = () => act(async () => recorder.onAudio?.(new Blob(['x'], { type: 'audio/webm' })))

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
