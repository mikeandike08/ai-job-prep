import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Home } from './Home'

function mockApi(over: Record<string, unknown>) {
  const base: Record<string, unknown> = {
    '/api/health': { version: '0.2.0', database: 'ok', demo_llm: false },
    '/api/settings/api-key': { configured: false },
    '/api/resumes/active': null,
    '/api/interviews': [],
    '/api/settings/models': { interview_turn: { provider: 'anthropic', model: 'x' } },
    '/api/usage/summary': { this_month_usd: 0, budget_usd: null, budget_state: 'none' },
    ...over,
  }
  vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
    const path = new URL(String(input), 'http://x').pathname
    const hit = Object.keys(base).find((k) => path === k)
    return Promise.resolve(new Response(JSON.stringify(hit ? base[hit] : {})))
  })
}

const renderHome = () =>
  render(
    <MemoryRouter>
      <Home />
    </MemoryRouter>,
  )

describe('Home', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
  })

  it('leads with setup when no AI is connected', async () => {
    mockApi({})
    renderHome()
    expect(await screen.findByRole('link', { name: /Get set up/ })).toHaveAttribute('href', '/settings')
    expect(await screen.findByText('Not connected yet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Start interview' })).toBeDisabled()
    expect(screen.getByRole('tab', { name: 'What you can practice' })).toHaveAttribute('aria-selected', 'true')

    // Help for people who've never bought API credits.
    const get = screen.getByRole('link', { name: /Get a Claude API key/ })
    expect(get).toHaveAttribute('href', 'https://platform.claude.com/settings/keys')
    expect(get).toHaveAttribute('target', '_blank')
    await userEvent.click(screen.getByRole('button', { name: /How to set up pay-as-you-go/ }))
    expect(screen.getByRole('link', { name: /Billing page/ })).toHaveAttribute(
      'href',
      'https://platform.claude.com/settings/billing',
    )
    expect(screen.getByText(/shown only once/)).toBeInTheDocument()
  })

  it('offers to start once connected, and shows past interviews first', async () => {
    mockApi({
      '/api/settings/api-key': { configured: true },
      '/api/resumes/active': { file_name: 'me.pdf' },
      '/api/interviews': [{ id: 'a', role_title: 'SWE', company: 'Acme', type: 'system_design',
        difficulty: 'hard', planned_minutes: 45, status: 'completed', report_score: 72,
        created_at: '2026-11-18T00:00:00Z' }],
    })  // prettier-ignore
    renderHome()
    expect(await screen.findByRole('link', { name: /Start a mock interview/ })).toBeInTheDocument()
    expect(await screen.findByText('You’re all set')).toBeInTheDocument()
    expect(screen.getByText('Using me.pdf')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Get a Claude API key/ })).not.toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Your interviews (1)' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByText('SWE at Acme')).toBeInTheDocument()
    expect(screen.getByText(/system design · hard/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('tab', { name: 'How it works' }))
    expect(screen.getByText('Your data')).toBeInTheDocument()
  })
})
