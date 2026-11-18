import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { InterviewRoom } from './InterviewRoom'

class FakeSocket {
  static last: FakeSocket
  sent: unknown[] = []
  onmessage: ((ev: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  url: string
  constructor(url: string) {
    this.url = url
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
  difficulty: 'medium', planned_minutes: 30, status: 'setup', record_audio: false, cost_usd: 0,
  started_at: null, ended_at: null, created_at: '2026-11-18T00:00:00Z',
}
const turn = (seq: number, speaker: string, text: string) => ({
  seq, speaker, text, created_at: '2026-11-18T00:00:00Z',
})

function renderRoom() {
  render(
    <MemoryRouter initialEntries={['/interviews/iv1']}>
      <Routes>
        <Route path="/interviews/:id" element={<InterviewRoom />} />
      </Routes>
    </MemoryRouter>,
  )
  return FakeSocket.last
}

describe('InterviewRoom', () => {
  beforeEach(() => {
    vi.stubGlobal('WebSocket', FakeSocket)
  })

  it('runs a turn: start, stream, answer, end', async () => {
    const ws = renderRoom()
    expect(ws.url).toMatch(/\/api\/interviews\/iv1\/ws$/)
    ws.emit({ type: 'history', interview: IV, turns: [], clock: null })
    expect(screen.getByRole('heading', { name: 'Backend Engineer at Acme' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Start interview' }))
    expect(ws.sent).toEqual([{ type: 'start', can_verify: false }])

    ws.emit({ type: 'status', message: 'Planning your interview…' })
    expect(screen.getByText('Planning your interview…')).toBeInTheDocument()
    ws.emit({ type: 'delta', text: 'Hi, I am Sam. ' })
    ws.emit({ type: 'delta', text: 'Tell me about yourself.' })
    expect(screen.getByText('Hi, I am Sam. Tell me about yourself.')).toBeInTheDocument()
    ws.emit({
      type: 'turn',
      turn: turn(0, 'interviewer', 'Hi, I am Sam. Tell me about yourself.'),
      clock: { used_min: 0, planned_min: 30, phase: 'normal' },
    })
    expect(screen.getByTestId('clock')).toHaveTextContent('0 / 30 min')

    const box = screen.getByLabelText('Your answer')
    await userEvent.type(box, 'I build data pipelines.{Enter}')
    expect(ws.sent.at(-1)).toEqual({
      type: 'answer',
      text: 'I build data pipelines.',
      audio_ref: null,
      code: null,
      run: null,
    })
    expect(screen.getByText('I build data pipelines.')).toBeInTheDocument()
    expect(box).toBeDisabled()

    ws.emit({ type: 'ended', reason: 'time' })
    expect(screen.getByRole('heading', { name: 'Interview complete' })).toBeInTheDocument()
  })

  it('resumes from history and shows errors', async () => {
    const ws = renderRoom()
    ws.emit({
      type: 'history',
      interview: { ...IV, status: 'live' },
      turns: [turn(0, 'interviewer', 'Why Kafka?')],
      clock: { used_min: 26, planned_min: 30, phase: 'wrap_up' },
    })
    expect(screen.getByText('Why Kafka?')).toBeInTheDocument()
    expect(screen.getByLabelText('Your answer')).toBeEnabled()
    ws.emit({ type: 'error', message: 'Rate limited by the AI provider.' })
    expect(screen.getByRole('alert')).toHaveTextContent('Rate limited')
  })

  it('shows voice controls when voice is set up, with a type-instead fallback', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      const body = url.endsWith('/api/voice/status')
        ? { tts_installed: true, tts_running: true, tts_managed: true, tts_detail: '',
            stt_downloaded: true, stt_model: 'small.en' }
        : url.endsWith('/api/settings/voice')
          ? { voice: 'af_heart', speech_speed: 1, stt_mode: 'push_to_talk', record_audio_default: false }
          : {}
      return Promise.resolve(new Response(JSON.stringify(body)))
    })
    const ws = renderRoom()
    ws.emit({
      type: 'history',
      interview: { ...IV, status: 'live' },
      turns: [turn(0, 'interviewer', 'Why Kafka?')],
      clock: null,
    })
    expect(await screen.findByTestId('voice-bar')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Voice on' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Start answering' })).toBeEnabled()

    await userEvent.click(screen.getByRole('button', { name: 'Captions on' }))
    expect(screen.queryByText('Why Kafka?')).not.toBeInTheDocument()
    expect(screen.getByText('🔊 (spoken)')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Type instead' }))
    expect(screen.getByLabelText('Your answer')).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: 'Use voice' }))
    expect(screen.getByTestId('voice-bar')).toBeInTheDocument()
  })
})
