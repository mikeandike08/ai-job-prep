import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { type ApiKeyStatus, type Health, api } from '../api/client'

export function Home() {
  const [health, setHealth] = useState<Health | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [key, setKey] = useState<ApiKeyStatus | null>(null)

  useEffect(() => {
    api.health().then(setHealth, () => setBackendDown(true))
    api.apiKeyStatus().then(setKey, () => {})
  }, [])

  return (
    <div className="stack">
      <h1>AI Job Prep</h1>
      <p className="lead">
        Practice software engineering interviews with an AI interviewer tailored to the job you
        want.
      </p>

      {backendDown && (
        <p role="alert" className="card error-text">
          Can't reach the backend. Start it with <code>uv run jobprep</code> in{' '}
          <code>backend/</code>.
        </p>
      )}

      {key && !key.configured && (
        <div className="card stack">
          <h2>Get set up</h2>
          <p>Add your Claude API key to start practicing.</p>
          <p>
            <Link className="button" to="/settings">
              Go to Settings
            </Link>
          </p>
        </div>
      )}

      {key?.configured && (
        <div className="card stack">
          <h2>Ready when you are</h2>
          <p className="muted">Mock interviews arrive in the next milestone.</p>
        </div>
      )}

      {health && (
        <p className="muted small" data-testid="backend-status">
          Backend v{health.version} · database {health.database}
        </p>
      )}
    </div>
  )
}
