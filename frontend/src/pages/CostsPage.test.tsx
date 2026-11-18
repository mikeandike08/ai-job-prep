import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { CostsPage } from './CostsPage'
import { DataSection } from './DataSection'

const SUMMARY = {
  this_month_usd: 0.5, all_time_usd: 0.75, budget_usd: 0.6, budget_state: 'near',
  months: [{ month: '2026-10', cost_usd: 0.25, calls: 3 }, { month: '2026-11', cost_usd: 0.5, calls: 6 }],
  tasks: [{ task: 'interviewer_turn', cost_usd: 0.4, calls: 6 }],
  interviews: [{ interview_id: 'iv1', label: 'BE at Acme', date: '2026-11-18T00:00:00Z', cost_usd: 0.5 }],
  avg_per_interview_usd: 0.5, local_calls: 2,
}

describe('CostsPage', () => {
  it('shows spend, budget state, breakdowns and saves a budget', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      Promise.resolve(new Response(JSON.stringify(SUMMARY))),
    )
    render(
      <MemoryRouter>
        <CostsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByText('of a $0.60 monthly budget')).toBeInTheDocument()
    expect(screen.getAllByText('$0.50').length).toBeGreaterThan(0)
    expect(screen.getByText('Live interviewer')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'BE at Acme' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Spend per month' })).toBeInTheDocument()

    const input = screen.getByLabelText('Monthly budget (USD)')
    await userEvent.clear(input)
    await userEvent.type(input, '5')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    const put = fetchMock.mock.calls.find(([, i]) => i?.method === 'PUT')
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ monthly_budget_usd: 5 })
  })
})

describe('DataSection', () => {
  it('requires typing DELETE before deleting everything', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockImplementation(() => Promise.resolve(new Response(null, { status: 204 })))
    render(<DataSection />)
    expect(screen.getByRole('link', { name: 'Export my data (.zip)' })).toHaveAttribute(
      'href',
      '/api/data/export',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Delete all my data…' }))
    const go = screen.getByRole('button', { name: 'Delete everything' })
    expect(go).toBeDisabled()
    await userEvent.type(screen.getByLabelText(/Type DELETE/), 'DELETE')
    await userEvent.click(go)
    expect(await screen.findByText('All interview data was deleted.')).toBeInTheDocument()
    expect(fetchMock.mock.calls[0][1]?.method).toBe('DELETE')
  })
})
