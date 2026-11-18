import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { InterviewRoom } from './InterviewRoom'

// CodeMirror needs real layout; a textarea stands in for it here.
vi.mock('../components/CodeEditor', () => ({
  default: ({ value, onChange }: { value: string; onChange: (v: string) => void }) => (
    <textarea aria-label="Code editor" value={value} onChange={(e) => onChange(e.target.value)} />
  ),
}))

class FakeSocket {
  static last: FakeSocket
  sent: Record<string, unknown>[] = []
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

const STARTERS = {
  python: 'def merge(intervals: list[list[int]]) -> list[list[int]]:\n    pass\n',
  javascript: 'function merge(intervals) {\n\n}\n',
  typescript: 'function merge(intervals: number[][]): number[][] {\n\n}\n',
  java: 'class Solution {}\n',
  cpp: 'class Solution {};\n',
  go: 'func merge(intervals [][]int) [][]int {\n\n}\n',
}
const PROBLEM = {
  title: 'Merge intervals',
  source: 'bank',
  leetcode: { number: 56, slug: 'merge-intervals', variant: false, url: 'https://leetcode.com/problems/merge-intervals/' },
  starters: STARTERS,
  statement: 'Merge overlapping intervals.\n\nReturn them sorted.',
  examples: [{ input: '[[1,3],[2,4]]', output: '[[1,4]]', explanation: 'They overlap.' }],
  constraints: ['n <= 10^5'],
}
const IV = {
  id: 'iv9', job_id: 'j1', company: 'Acme', role_title: 'BE', type: 'coding', difficulty: 'medium',
  planned_minutes: 45, status: 'live', record_audio: false, include_coding: true, problem: PROBLEM,
  cost_usd: 0, report_score: null, report_partial: null, started_at: null, ended_at: null,
  created_at: '2026-11-18T00:00:00Z',
}
const turn = (seq: number, speaker: string, text: string) => ({
  seq, speaker, text, created_at: '2026-11-18T00:00:00Z',
})

describe('InterviewRoom (coding)', () => {
  beforeEach(() => {
    vi.stubGlobal('WebSocket', FakeSocket)
    localStorage.clear()
  })

  it('shows the problem and editor, and sends code only when it changed', async () => {
    render(
      <MemoryRouter initialEntries={['/interviews/iv9']}>
        <Routes>
          <Route path="/interviews/:id" element={<InterviewRoom />} />
        </Routes>
      </MemoryRouter>,
    )
    const ws = FakeSocket.last
    ws.emit({ type: 'history', interview: IV, turns: [turn(0, 'interviewer', 'Your approach?')],
              clock: null })  // prettier-ignore

    expect(screen.getByText('Merge intervals')).toBeInTheDocument()
    expect(screen.getByText('Return them sorted.')).toBeInTheDocument()
    const editor = await screen.findByLabelText('Code editor')
    expect((editor as HTMLTextAreaElement).value).toBe(STARTERS.python)
    expect(screen.getByRole('link', { name: 'LeetCode 56' })).toHaveAttribute(
      'href',
      'https://leetcode.com/problems/merge-intervals/',
    )
    expect(screen.getByText('Interviewer is up to date')).toBeInTheDocument() // stub isn't "changes"

    // Switching language swaps the untouched stub.
    await userEvent.selectOptions(screen.getByLabelText('Language'), 'go')
    expect((editor as HTMLTextAreaElement).value).toBe(STARTERS.go)

    await userEvent.clear(editor)
    await userEvent.type(editor, 'func merge() {{}')
    expect(screen.getByText('Unsent changes')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Send code update' }))
    expect(ws.sent.at(-1)).toEqual({
      type: 'answer',
      text: '',
      audio_ref: null,
      code: { language: 'go', content: 'func merge() {}' },
      run: null,
    })
    expect(screen.getByText('Shared code (1 lines, go)')).toBeInTheDocument()

    // Interviewer replies; a text answer with unchanged code sends no code.
    ws.emit({ type: 'turn', turn: turn(2, 'interviewer', 'Complexity?'),
              clock: { used_min: 5, planned_min: 45, phase: 'normal' } })  // prettier-ignore
    expect(screen.getByText('Interviewer is up to date')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Your answer'), 'O(n log n){Enter}')
    expect(ws.sent.at(-1)).toEqual({
      type: 'answer',
      text: 'O(n log n)',
      audio_ref: null,
      code: null,
      run: null,
    })
  })
})
