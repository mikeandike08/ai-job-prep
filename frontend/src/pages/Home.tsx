import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
  type ApiKeyStatus,
  type Health,
  type Interview,
  type Resume,
  type TaskModels,
  type UsageSummary,
  api,
  typeLabel,
} from '../api/client'

function label(iv: Interview) {
  return [iv.role_title, iv.company].filter(Boolean).join(' at ') || 'Mock interview'
}

export function Home() {
  const [health, setHealth] = useState<Health | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [key, setKey] = useState<ApiKeyStatus | null>(null)
  const [resume, setResume] = useState<Resume | null | undefined>(undefined)
  const [interviews, setInterviews] = useState<Interview[]>([])
  const [models, setModels] = useState<TaskModels | null>(null)
  const [usage, setUsage] = useState<UsageSummary | null>(null)

  useEffect(() => {
    api.health().then(setHealth, () => setBackendDown(true))
    api.apiKeyStatus().then(setKey, () => {})
    api.activeResume().then(setResume, () => {})
    api.interviews().then(setInterviews, () => {})
    api.taskModels().then(setModels, () => {})
    api.usage().then(setUsage, () => {})
  }, [])

  const usesClaude = models ? Object.values(models).some((m) => m.provider === 'anthropic') : true
  const ready = !!health?.demo_llm || !!key?.configured || (models !== null && !usesClaude)
  const needsSetup = key !== null && !ready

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

      {usage && (usage.budget_state === 'near' || usage.budget_state === 'over') && (
        <p role="status" className="card warn-text">
          You’ve spent ${usage.this_month_usd.toFixed(2)} of your ${usage.budget_usd?.toFixed(2)}{' '}
          monthly budget. <Link to="/costs">See costs</Link> or switch to Hybrid or Free in{' '}
          <Link to="/settings">Settings</Link>.
        </p>
      )}

      {needsSetup && (
        <div className="card stack">
          <h2>Get set up</h2>
          <p>
            Add your Claude API key, or switch to the free mode that runs on your own computer.
          </p>
          <p>
            <Link className="button" to="/settings">
              Go to Settings
            </Link>
          </p>
        </div>
      )}

      {ready && (
        <div className="card stack">
          <h2>Ready when you are</h2>
          <p className="muted">
            {resume
              ? `Using your resume: ${resume.file_name}.`
              : 'Tip: upload your resume first so the interviewer can ask about your own work.'}{' '}
            <Link to="/resume">{resume ? 'Change' : 'Upload resume'}</Link>
          </p>
          <p>
            <Link className="button" to="/interviews/new">
              Start a mock interview
            </Link>
          </p>
        </div>
      )}

      {interviews.length > 0 && (
        <section className="card stack" aria-labelledby="past-heading">
          <h2 id="past-heading">Your interviews</h2>
          <ul className="list">
            {interviews.map((iv) => (
              <li key={iv.id}>
                <Link
                  to={
                    iv.status === 'completed'
                      ? `/interviews/${iv.id}/report`
                      : `/interviews/${iv.id}`
                  }
                >
                  {label(iv)}
                </Link>{' '}
                {iv.report_score !== null && (
                  <span className="pill">{Math.round(iv.report_score)}</span>
                )}{' '}
                <span className="muted small">
                  {typeLabel(iv.type)} · {iv.difficulty} · {iv.planned_minutes} min ·{' '}
                  {new Date(iv.created_at).toLocaleDateString()}
                  {iv.status !== 'completed' && ` · ${iv.status === 'live' ? 'in progress' : iv.status}`}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {health?.demo_llm && (
        <p className="pill warn">Demo mode: answers are canned, no AI model is called.</p>
      )}

      {health && (
        <p className="muted small" data-testid="backend-status">
          Backend v{health.version} · database {health.database}
        </p>
      )}
    </div>
  )
}
