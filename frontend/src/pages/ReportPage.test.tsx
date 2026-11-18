import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { ProgressPage } from './ProgressPage'
import { ReportPage } from './ReportPage'

const IV = {
  id: 'iv1', job_id: 'j1', company: 'Acme', role_title: 'Backend Engineer', type: 'both',
  difficulty: 'medium', planned_minutes: 30, status: 'completed', record_audio: false,
  cost_usd: 0, report_score: null, report_partial: null, started_at: null, ended_at: null,
  created_at: '2026-11-18T00:00:00Z', turns: [],
}
const REPORT = {
  id: 'r1', interview_id: 'iv1', rubric_version: 'v1', overall_score: 75,
  scores: {
    communication: { name: 'Communication', group: 'behavioral', score: 4, evidence: '', comment: 'Clear.' },
    technical_depth: { name: 'Technical depth', group: 'technical', score: null, evidence: '', comment: 'n/a' },
  },
  strengths: [{ title: 'Specific', quote: 'I cut latency 40%', why: 'Numbers help.' }],
  improvements: [{ title: 'Ownership', quote: 'we did it', suggestion: 'Say I.', better_answer: 'I designed it.' }],
  summary: 'Solid interview.', question_notes: [], next_focus: ['Trade-offs'],
  provider: 'anthropic', model: 'claude-opus-5-5', partial: false, created_at: '2026-11-18T00:00:00Z',
}
const point = (id: string, score: number, extra = {}) => ({
  interview_id: id, date: '2026-11-18T00:00:00Z', company: 'Acme', role_title: 'BE',
  type: 'both', difficulty: 'medium', overall_score: score,
  scores: { communication: 4, technical_depth: 2 }, grader: 'anthropic:claude-opus-5-5',
  rubric_version: 'v1', partial: false, ...extra,
})

function mock(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    const body = routes[key]
    return Promise.resolve(
      new Response(JSON.stringify(body ?? null), { status: key in routes ? 200 : 404 }),
    )
  })
}

describe('ReportPage', () => {
  it('generates the report when none exists and renders it', async () => {
    const fetchMock = mock({
      'GET /api/interviews/iv1': IV,
      'GET /api/interviews/iv1/report': null,
      'POST /api/interviews/iv1/report': REPORT,
    })
    render(
      <MemoryRouter initialEntries={['/interviews/iv1/report']}>
        <Routes>
          <Route path="/interviews/:id/report" element={<ReportPage />} />
        </Routes>
      </MemoryRouter>,
    )
    expect(await screen.findByText('75')).toBeInTheDocument()
    expect(screen.getByText('Solid interview.')).toBeInTheDocument()
    expect(screen.getByText('“I designed it.”')).toBeInTheDocument()
    expect(screen.getByLabelText('4 out of 5')).toBeInTheDocument()
    expect(screen.getByText('Not assessed')).toBeInTheDocument()
    const posts = fetchMock.mock.calls.filter(([, i]) => i?.method === 'POST')
    expect(posts).toHaveLength(1)
  })
})

describe('ProgressPage', () => {
  it('charts scores, filters partials, and offers a table', async () => {
    mock({ 'GET /api/progress': [point('a', 50), point('b', 70), point('c', 20, { partial: true })] })
    render(
      <MemoryRouter>
        <ProgressPage />
      </MemoryRouter>,
    )
    const svg = await screen.findByRole('img')
    expect(svg).toHaveAccessibleName('Overall score across 2 graded interviews')
    await userEvent.hover(screen.getAllByTestId('hit')[1])
    expect(screen.getByRole('status')).toHaveTextContent('70 / 100')

    await userEvent.click(screen.getByLabelText('Include partial interviews'))
    expect(screen.getByRole('img')).toHaveAccessibleName('Overall score across 3 graded interviews')

    await userEvent.click(screen.getByRole('button', { name: 'Show as table' }))
    expect(screen.getAllByRole('row')).toHaveLength(4)
    expect(screen.getByLabelText('Average by area', { exact: false })).toBeInTheDocument()
  })
})
