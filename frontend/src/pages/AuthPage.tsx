import { type FormEvent, useState } from 'react'
import { type Me, api } from '../api/client'

/** Sign in or create an account (hosted app only). */
export function AuthPage({ signupOpen, onDone }: { signupOpen: boolean; onDone: (me: Me) => void }) {
  const [mode, setMode] = useState<'signin' | 'signup'>(signupOpen ? 'signup' : 'signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const creating = mode === 'signup'

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onDone(creating ? await api.signup(email, password) : await api.login(email, password))
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="auth">
      <div className="auth-intro">
        <p className="eyebrow">Mock interviews for software engineers</p>
        <h1>Practice the interview before the interview.</h1>
        <p className="lead">
          An AI interviewer tailored to the job you want, with a scored report after every
          session. Bring your own Claude API key: you pay Anthropic directly, usually cents per
          interview.
        </p>
      </div>

      <form className="card auth-card stack" onSubmit={submit} aria-labelledby="auth-heading">
        <h2 id="auth-heading">{creating ? 'Create your account' : 'Welcome back'}</h2>
        <div className="field">
          <label htmlFor="auth-email">Email</label>
          <input
            id="auth-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="auth-password">Password</label>
          <input
            id="auth-password"
            type="password"
            autoComplete={creating ? 'new-password' : 'current-password'}
            minLength={creating ? 10 : undefined}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {creating && <span className="muted small">At least 10 characters.</span>}
        </div>
        {error && (
          <p role="alert" className="error-text">
            {error}
          </p>
        )}
        <button type="submit" className="lg" disabled={busy}>
          {busy ? 'One moment…' : creating ? 'Create account' : 'Sign in'}
        </button>
        {signupOpen && (
          <p className="muted small">
            {creating ? 'Already have an account? ' : 'New here? '}
            <button
              type="button"
              className="link"
              onClick={() => {
                setMode(creating ? 'signin' : 'signup')
                setError(null)
              }}
            >
              {creating ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        )}
      </form>
    </div>
  )
}
