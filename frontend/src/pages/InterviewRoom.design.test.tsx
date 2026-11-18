import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { BoardElement } from '../api/client'
import { InterviewRoom } from './InterviewRoom'

// Stand-in for Excalidraw: a button that "draws" by reporting new elements.
const board = vi.hoisted(() => ({
  initial: null as unknown,
  draw: null as null | ((e: BoardElement[]) => void),
}))
vi.mock('../whiteboard/Whiteboard', () => ({
  default: (props: { initial: unknown; onChange?: (e: BoardElement[]) => void }) => {
    board.initial = props.initial
    board.draw = props.onChange ?? null
    return <div>board</div>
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
  id: 'iv2', job_id: 'j1', company: 'Acme', role_title: 'Backend Engineer',
  type: 'system_design', difficulty: 'medium', planned_minutes: 45, status: 'live',
  record_audio: false, include_coding: false, cost_usd: 0, started_at: null, ended_at: null,
  created_at: '2026-11-18T00:00:00Z',
  problem: { kind: 'design', id: 'sd-chat', title: 'Design a chat service',
             prompt: 'Design a messaging app.', source: 'bank', tags: [] },
} // prettier-ignore
const at = '2026-11-18T00:00:00Z'
const box = (id: string, version = 1): BoardElement => ({
  id,
  type: 'rectangle',
  version,
})

function renderRoom(turns: object[]) {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}'))
  render(
    <MemoryRouter initialEntries={['/interviews/iv2']}>
      <Routes>
        <Route path="/interviews/:id" element={<InterviewRoom />} />
      </Routes>
    </MemoryRouter>,
  )
  const ws = FakeSocket.last
  ws.emit({ type: 'history', interview: IV, turns, clock: null })
  return ws
}

describe('InterviewRoom (system design)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
    vi.stubGlobal('WebSocket', FakeSocket)
  })

  it('shows the prompt and sends the board only when it changed', async () => {
    const ws = renderRoom([
      {
        seq: 0,
        speaker: 'interviewer',
        text: 'Where to start?',
        created_at: at,
      },
    ])
    expect(screen.getByText('Design a chat service')).toBeInTheDocument()
    expect(screen.getByText('Design a messaging app.')).toBeInTheDocument()
    await screen.findByText('board')
    const update = screen.getByRole('button', {
      name: 'Send whiteboard update',
    })
    expect(update).toBeDisabled()

    act(() => board.draw?.([box('a'), { ...box('gone'), isDeleted: true }]))
    expect(screen.getByText('Unsent changes')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Your answer'), 'Gateways first{Enter}')
    expect(ws.sent.at(-1)).toMatchObject({
      type: 'answer',
      text: 'Gateways first',
      diagram: [box('a')],
    })
    expect(screen.getByText('Shared whiteboard (1 box, 0 connections)')).toBeInTheDocument()

    ws.emit({
      type: 'turn',
      turn: { seq: 2, speaker: 'interviewer', text: 'Why?', created_at: at },
      clock: { used_min: 1, planned_min: 45, phase: 'normal' },
    })
    await userEvent.type(screen.getByLabelText('Your answer'), 'Latency{Enter}')
    expect(ws.sent.at(-1)).not.toHaveProperty('diagram')

    act(() => board.draw?.([box('a', 2)]))
    ws.emit({
      type: 'turn',
      turn: { seq: 4, speaker: 'interviewer', text: 'Go on.', created_at: at },
      clock: { used_min: 2, planned_min: 45, phase: 'normal' },
    })
    await userEvent.click(screen.getByRole('button', { name: 'Send whiteboard update' }))
    expect(ws.sent.at(-1)).toMatchObject({ text: '', diagram: [box('a', 2)] })
  })

  it('restores the last shared board, or unsent work from this browser', async () => {
    renderRoom([
      { seq: 0, speaker: 'interviewer', text: 'Hi', created_at: at },
      {
        seq: 1,
        speaker: 'candidate',
        text: 'Here',
        created_at: at,
        diagram: [box('a')],
      },
      { seq: 2, speaker: 'interviewer', text: 'Ok', created_at: at },
    ])
    await screen.findByText('board')
    expect(board.initial).toEqual([box('a')])
    expect(screen.getByText('Interviewer is up to date')).toBeInTheDocument()
  })
})
