import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { UNAUTHORIZED_EVENT } from './api/client'

const hostedNoUser = { mode: 'hosted', signup_open: true, user: null }
const ada = { id: 'u1', name: 'ada', email: 'ada@example.com' }

function mockFetch(me: object, onSignup?: (body: unknown) => void) {
  vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    const path = new URL(String(input), 'http://x').pathname
    if (path === '/api/auth/me') return Promise.resolve(new Response(JSON.stringify(me)))
    if (path === '/api/auth/signup') {
      onSignup?.(JSON.parse(String(init?.body)))
      return Promise.resolve(
        new Response(JSON.stringify({ ...hostedNoUser, user: ada }), { status: 201 }),
      )
    }
    const empty: Record<string, string> = { '/api/interviews': '[]', '/api/resumes/active': 'null' }
    return Promise.resolve(new Response(empty[path] ?? '{}'))
  })
}

describe('App (hosted sign-in)', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('asks a signed-out visitor to create an account, then shows the app', async () => {
    const sent: unknown[] = []
    mockFetch(hostedNoUser, (b) => sent.push(b))
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByRole('heading', { name: 'Create your account' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct horse battery')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(sent).toEqual([{ email: 'ada@example.com', password: 'correct horse battery' }])
    expect(await screen.findByText('ada@example.com')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument()

    // A later 401 (session expired) returns to sign-in.
    act(() => {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    })
    expect(await screen.findByRole('heading', { name: 'Create your account' })).toBeInTheDocument()
  })

  it('local mode has no sign-in', async () => {
    mockFetch({ mode: 'local', signup_open: false, user: { id: 'u', name: 'Me', email: null } })
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByRole('link', { name: 'Settings' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sign out' })).not.toBeInTheDocument()
  })
})
