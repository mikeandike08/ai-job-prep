import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import {
  type ApiKeyStatus,
  type Health,
  type Interview,
  type InterviewType,
  type Resume,
  type TaskModels,
  type UsageSummary,
  api,
  typeLabel,
} from '../api/client'
import { useHosted } from '../account'
import { ApiKeyHelp } from '../components/ApiKeyGuide'

function label(iv: Interview) {
  return [iv.role_title, iv.company].filter(Boolean).join(' at ') || 'Mock interview'
}

const PRACTICE: { type: InterviewType; title: string; blurb: string }[] = [
  { type: 'behavioral', title: 'Behavioral', blurb: 'STAR stories about your past work, scored for structure and impact.' },
  { type: 'technical', title: 'Technical', blurb: 'Talk through your projects, the stack and the trade-offs you made.' },
  { type: 'coding', title: 'Coding', blurb: 'Solve a LeetCode-style or company-style problem in a shared editor and run tests.' },
  { type: 'system_design', title: 'System design', blurb: 'Design a system on a whiteboard while the interviewer probes your choices.' },
]  // prettier-ignore

type TabId = 'recent' | 'practice' | 'about'
const TAB_KEY = 'jobprep.home.tab'

function readTab(): TabId | null {
  try {
    const t = localStorage.getItem(TAB_KEY)
    return t === 'recent' || t === 'practice' || t === 'about' ? t : null
  } catch {
    return null
  }
}

function Step({
  n,
  done,
  current,
  title,
  status,
  children,
  action,
  extra,
}: {
  n: number
  done: boolean
  current: boolean
  title: string
  status: string
  children: ReactNode
  action: ReactNode
  /** Shown under the step, full width (e.g. help for getting an API key). */
  extra?: ReactNode
}) {
  return (
    <li className={`step ${done ? 'done' : ''} ${current ? 'current' : ''}`}>
      <span className="step-badge" aria-hidden>
        {done ? '✓' : n}
      </span>
      <div className="step-body">
        <h3>
          {title} <span className="visually-hidden">({done ? 'done' : 'to do'})</span>
        </h3>
        <p className="muted small">{children}</p>
        <p className={`step-status small ${done ? 'ok-text' : 'muted'}`}>{status}</p>
      </div>
      <div className="step-action">{action}</div>
      {extra && <div className="step-extra">{extra}</div>}
    </li>
  )
}

export function Home() {
  const hosted = useHosted()
  const [health, setHealth] = useState<Health | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [key, setKey] = useState<ApiKeyStatus | null>(null)
  const [resume, setResume] = useState<Resume | null | undefined>(undefined)
  const [interviews, setInterviews] = useState<Interview[] | null>(null)
  const [models, setModels] = useState<TaskModels | null>(null)
  const [usage, setUsage] = useState<UsageSummary | null>(null)
  const [tab, setTab] = useState<TabId | null>(readTab)
  const tabRefs = useRef<Record<TabId, HTMLButtonElement | null>>({
    recent: null,
    practice: null,
    about: null,
  })

  useEffect(() => {
    api.health().then(setHealth, () => setBackendDown(true))
    api.apiKeyStatus().then(setKey, () => {})
    api.activeResume().then(setResume, () => setResume(null))
    api.interviews().then(setInterviews, () => setInterviews([]))
    api.taskModels().then(setModels, () => {})
    api.usage().then(setUsage, () => {})
  }, [])

  const usesClaude = models ? Object.values(models).some((m) => m.provider === 'anthropic') : true
  const aiReady = !!health?.demo_llm || !!key?.configured || (models !== null && !usesClaude)
  const loaded = key !== null || backendDown
  const hasResume = !!resume
  const past = interviews ?? []
  const inProgress = past.find((iv) => iv.status === 'live')
  const current = !aiReady ? 1 : !hasResume ? 2 : 3

  const aiStatus = health?.demo_llm
    ? 'Demo mode: no model is called'
    : key?.configured
      ? 'Claude API key connected'
      : aiReady
        ? 'Using a local model (Free mode)'
        : 'Not connected yet'

  const activeTab: TabId = tab ?? (past.length > 0 ? 'recent' : 'practice')
  const tabs: { id: TabId; label: string }[] = [
    { id: 'recent', label: past.length ? `Your interviews (${past.length})` : 'Your interviews' },
    { id: 'practice', label: 'What you can practice' },
    { id: 'about', label: 'How it works' },
  ]

  function choose(id: TabId) {
    setTab(id)
    try {
      localStorage.setItem(TAB_KEY, id)
    } catch {
      // per-browser convenience only
    }
  }

  function onTabKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const delta = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!delta) return
    e.preventDefault()
    const next = tabs[(i + delta + tabs.length) % tabs.length].id
    choose(next)
    tabRefs.current[next]?.focus()
  }

  const primary = inProgress
    ? { to: `/interviews/${inProgress.id}`, text: 'Resume your interview' }
    : aiReady
      ? { to: '/interviews/new', text: 'Start a mock interview' }
      : { to: '/settings', text: 'Get set up — it takes a minute' }

  return (
    <div className="home">
      <section className="hero">
        <p className="eyebrow">Mock interviews for software engineers</p>
        <h1>Practice the interview before the interview.</h1>
        <p className="lead">
          An AI interviewer tailored to the job you want: behavioral, technical, coding and
          system design rounds, with a scored report after every session.
        </p>
        <div className="cta-row">
          <Link className="button lg" to={primary.to}>
            {primary.text} <span aria-hidden>→</span>
          </Link>
          {past.some((iv) => iv.report_score !== null) ? (
            <Link className="button secondary lg" to="/progress">
              See your progress
            </Link>
          ) : (
            <button
              type="button"
              className="secondary lg"
              onClick={() => {
                choose('about')
                tabRefs.current.about?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
              }}
            >
              How it works
            </button>
          )}
        </div>
      </section>

      {backendDown && (
        <p role="alert" className="card error-text">
          Can't reach the app's engine. If you're running from source, start it with{' '}
          <code>uv run jobprep</code> in <code>backend/</code>.
        </p>
      )}
      {usage && (usage.budget_state === 'near' || usage.budget_state === 'over') && (
        <p role="status" className="card warn-text">
          You’ve spent ${usage.this_month_usd.toFixed(2)} of your ${usage.budget_usd?.toFixed(2)}{' '}
          monthly budget. <Link to="/costs">See costs</Link> or switch to Hybrid or Free in{' '}
          <Link to="/settings">Settings</Link>.
        </p>
      )}

      {loaded && (
        <section aria-labelledby="steps-heading" className="steps-section">
          <h2 id="steps-heading">
            {aiReady && hasResume ? 'You’re all set' : 'Get started in three steps'}
          </h2>
          <ol className="steps">
            <Step
              n={1}
              done={aiReady}
              current={current === 1}
              title="Connect an AI model"
              status={aiStatus}
              extra={aiReady ? undefined : <ApiKeyHelp />}
              action={
                <Link className={`button ${current === 1 ? '' : 'secondary'}`} to="/settings">
                  {aiReady ? 'Change' : 'Add API key'}
                </Link>
              }
            >
              {hosted
                ? 'Paste your own Claude API key. You pay Anthropic directly, about $0.02–$0.50 per interview.'
                : 'Paste your own Claude API key (about $0.02–$0.50 per interview), or run free on your computer.'}
            </Step>
            <Step
              n={2}
              done={hasResume}
              current={current === 2}
              title="Add your resume"
              status={hasResume ? `Using ${resume?.file_name}` : 'Optional, but recommended'}
              action={
                <Link className={`button ${current === 2 ? '' : 'secondary'}`} to="/resume">
                  {hasResume ? 'Replace' : 'Upload resume'}
                </Link>
              }
            >
              {hosted
                ? 'So the interviewer asks about your own projects. Only you can see it.'
                : 'So the interviewer asks about your own projects. It stays on this computer.'}
            </Step>
            <Step
              n={3}
              done={false}
              current={current === 3}
              title="Pick a job and start"
              status={aiReady ? 'Ready when you are' : 'Finish step 1 first'}
              action={
                aiReady ? (
                  <Link
                    className={`button ${current === 3 ? '' : 'secondary'}`}
                    to="/interviews/new"
                  >
                    Start interview
                  </Link>
                ) : (
                  <button type="button" className="secondary" disabled>
                    Start interview
                  </button>
                )
              }
            >
              Paste a job description, choose the type, length and difficulty. Your report is
              ready when you finish.
            </Step>
          </ol>
        </section>
      )}

      <section className="tabs-card card">
        <div className="tabs" role="tablist" aria-label="More">
          {tabs.map((t, i) => (
            <button
              key={t.id}
              ref={(el) => {
                tabRefs.current[t.id] = el
              }}
              type="button"
              role="tab"
              id={`tab-${t.id}`}
              aria-selected={activeTab === t.id}
              aria-controls={`panel-${t.id}`}
              tabIndex={activeTab === t.id ? 0 : -1}
              className="tab"
              onClick={() => choose(t.id)}
              onKeyDown={(e) => onTabKey(e, i)}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div
          role="tabpanel"
          id={`panel-${activeTab}`}
          aria-labelledby={`tab-${activeTab}`}
          className="tab-panel"
        >
          {activeTab === 'recent' &&
            (past.length === 0 ? (
              <div className="empty">
                <p className="muted">No interviews yet. Your reports and scores will show up here.</p>
                {aiReady && (
                  <Link className="button secondary" to="/interviews/new">
                    Start your first one
                  </Link>
                )}
              </div>
            ) : (
              <ul className="interview-list">
                {past.slice(0, 8).map((iv) => (
                  <li key={iv.id}>
                    <Link
                      to={
                        iv.status === 'completed'
                          ? `/interviews/${iv.id}/report`
                          : `/interviews/${iv.id}`
                      }
                    >
                      <span className="iv-title">{label(iv)}</span>
                      <span className="muted small">
                        {typeLabel(iv.type)} · {iv.difficulty} · {iv.planned_minutes} min ·{' '}
                        {new Date(iv.created_at).toLocaleDateString()}
                        {iv.status !== 'completed' &&
                          ` · ${iv.status === 'live' ? 'in progress' : iv.status}`}
                      </span>
                      {iv.report_score !== null && (
                        <span className="score-chip" aria-label={`Score ${Math.round(iv.report_score)}`}>
                          {Math.round(iv.report_score)}
                        </span>
                      )}
                    </Link>
                  </li>
                ))}
                {past.length > 8 && (
                  <li className="more">
                    <Link to="/progress">See all {past.length} in Progress</Link>
                  </li>
                )}
              </ul>
            ))}

          {activeTab === 'practice' && (
            <ul className="practice-grid">
              {PRACTICE.map((p) => (
                <li key={p.type}>
                  <Link className="practice-card" to={`/interviews/new?type=${p.type}`}>
                    <strong>{p.title}</strong>
                    <span className="muted small">{p.blurb}</span>
                    <span className="practice-go small">Practice this →</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          {activeTab === 'about' && (
            <div className="about-grid">
              <div>
                <h3>How a session works</h3>
                <ol className="small muted">
                  <li>We research the company and write an interviewer for that job.</li>
                  <li>You talk (or type) through a timed interview, like the real thing.</li>
                  <li>You get scores by area, quotes from your answers and what to try next.</li>
                </ol>
              </div>
              <div>
                <h3>Your data</h3>
                <p className="small muted">
                  {hosted
                    ? 'Your resume, transcripts and reports are stored in your account and only you can see them. Interview text goes to Claude using your own key. '
                    : 'Your resume, transcripts and recordings stay on this computer. Only the interview text goes to the AI model you choose. '}
                  Export or delete everything in <Link to="/settings">Settings</Link>.
                </p>
              </div>
              <div>
                <h3>Cost</h3>
                <p className="small muted">
                  You bring your own Claude key and pay Anthropic directly, usually cents per
                  interview. Set a monthly budget in <Link to="/costs">Costs</Link>
                  {hosted ? '.' : ', or use Free mode for $0.'}
                </p>
              </div>
            </div>
          )}
        </div>
      </section>

      <footer className="home-foot muted small">
        {health?.demo_llm && <span className="pill warn">Demo mode</span>}
        {health && <span data-testid="backend-status">v{health.version}</span>}
      </footer>
    </div>
  )
}
