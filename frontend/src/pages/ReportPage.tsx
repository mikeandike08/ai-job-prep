import { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import {
  type DimensionResult,
  type Interview,
  type Report,
  type Turn,
  api,
  typeLabel,
} from '../api/client'

const Whiteboard = lazy(() => import('../whiteboard/Whiteboard'))

const GROUP_LABELS: Record<DimensionResult['group'], string> = {
  behavioral: 'Behavioral',
  technical: 'Technical',
  resume: 'Your resume',
  coding: 'Coding',
  design: 'System design',
}

function Score({ value }: { value: number | null }) {
  if (value === null) return <span className="muted small">Not assessed</span>
  return (
    <span className="score-pips" aria-label={`${value} out of 5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <span key={i} className={`pip ${i <= value ? 'on' : ''}`} />
      ))}
      <span className="small">{value}/5</span>
    </span>
  )
}

export function ReportPage() {
  const { id = '' } = useParams()
  const [interview, setInterview] = useState<(Interview & { turns: Turn[] }) | null>(null)
  const [report, setReport] = useState<Report | null>(null)
  const [busy, setBusy] = useState(false)
  const [boardOpen, setBoardOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showTranscript, setShowTranscript] = useState(false)
  const requested = useRef(false)
  const navigate = useNavigate()

  async function remove() {
    if (!window.confirm('Delete this interview, its report and any recordings? This can’t be undone.'))
      return
    try {
      await api.deleteInterview(id)
      navigate('/')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const generate = useCallback(
    async (regenerate = false) => {
      setBusy(true)
      setError(null)
      try {
        setReport(await api.createReport(id, regenerate))
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setBusy(false)
      }
    },
    [id],
  )

  useEffect(() => {
    api.interview(id).then(setInterview, (e: Error) => setError(e.message))
    api.report(id).then((r) => {
      if (r) setReport(r)
      else if (!requested.current) {
        requested.current = true
        void generate()
      }
    }, (e: Error) => setError(e.message))
  }, [id, generate])

  const title = interview
    ? [interview.role_title, interview.company].filter(Boolean).join(' at ') || 'Mock interview'
    : 'Report'
  const groups = report
    ? (['design', 'coding', 'behavioral', 'technical', 'resume'] as const).filter((g) =>
        Object.values(report.scores).some((d) => d.group === g),
      )
    : []

  return (
    <div className="stack">
      <div>
        <h1>{title}</h1>
        {interview && (
          <p className="muted small">
            {typeLabel(interview.type)} · {interview.difficulty} · {interview.planned_minutes} min ·{' '}
            {new Date(interview.created_at).toLocaleDateString()}
          </p>
        )}
      </div>

      {busy && !report && (
        <p className="card muted">Writing your report… this usually takes under a minute.</p>
      )}
      {error && (
        <div className="card stack">
          <p role="alert" className="error-text">
            {error}
          </p>
          <div>
            <button type="button" onClick={() => void generate()} disabled={busy}>
              Try again
            </button>
          </div>
        </div>
      )}

      {report && (
        <>
          <section className="card score-hero" aria-label="Overall score">
            <div>
              <span className="hero-number">{Math.round(report.overall_score)}</span>
              <span className="muted"> / 100</span>
            </div>
            <div className="stack-sm">
              <p>{report.summary}</p>
              {report.partial && (
                <p className="pill warn">Partial interview: ended early, so this is less reliable</p>
              )}
            </div>
          </section>

          <div className="two-col">
            <section className="card stack-sm" aria-labelledby="strengths-heading">
              <h2 id="strengths-heading">What went well</h2>
              {report.strengths.map((s, i) => (
                <div key={i} className="stack-sm">
                  <h3>{s.title}</h3>
                  {s.quote && <blockquote>“{s.quote}”</blockquote>}
                  <p className="muted">{s.why}</p>
                </div>
              ))}
            </section>
            <section className="card stack-sm" aria-labelledby="improve-heading">
              <h2 id="improve-heading">What to improve</h2>
              {report.improvements.map((s, i) => (
                <div key={i} className="stack-sm">
                  <h3>{s.title}</h3>
                  {s.quote && <blockquote>You said: “{s.quote}”</blockquote>}
                  <p>{s.suggestion}</p>
                  <p className="better">
                    <span className="small muted">Try saying it like this</span>
                    <br />“{s.better_answer}”
                  </p>
                </div>
              ))}
            </section>
          </div>

          <section className="card stack" aria-labelledby="rubric-heading">
            <h2 id="rubric-heading">Scores by area</h2>
            {groups.map((g) => (
              <div key={g} className="stack-sm">
                <h3>{GROUP_LABELS[g]}</h3>
                <table className="rubric">
                  <tbody>
                    {Object.entries(report.scores)
                      .filter(([, d]) => d.group === g)
                      .map(([key, d]) => (
                        <tr key={key}>
                          <th scope="row">{d.name}</th>
                          <td>
                            <Score value={d.score} />
                          </td>
                          <td className="muted small">{d.comment}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            ))}
          </section>

          {report.next_focus.length > 0 && (
            <section className="card stack-sm" aria-labelledby="next-heading">
              <h2 id="next-heading">Focus for next time</h2>
              <ul>
                {report.next_focus.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </section>
          )}

          {report.final_code && (
            <details className="card stack-sm">
              <summary>
                <strong>Your final code</strong>{' '}
                <span className="muted small">({report.final_code.language})</span>
              </summary>
              <pre className="code-view">{report.final_code.code}</pre>
            </details>
          )}

          {report.final_diagram && report.final_diagram.length > 0 && (
            <details
              className="card stack-sm"
              onToggle={(e) => setBoardOpen((e.target as HTMLDetailsElement).open)}
            >
              <summary>
                <strong>Your final whiteboard</strong>
              </summary>
              {boardOpen && (
                <div className="whiteboard-box report-board">
                  <Suspense fallback={<p className="muted small">Loading whiteboard…</p>}>
                    <Whiteboard initial={report.final_diagram} readOnly />
                  </Suspense>
                </div>
              )}
            </details>
          )}

          {report.question_notes.length > 0 && (
            <section className="card stack-sm" aria-labelledby="notes-heading">
              <h2 id="notes-heading">Question by question</h2>
              {report.question_notes.map((q, i) => (
                <p key={i}>
                  <strong>{q.question}</strong>
                  <br />
                  <span className="muted">{q.note}</span>
                </p>
              ))}
            </section>
          )}

          <div className="row center">
            <button type="button" className="secondary" onClick={() => setShowTranscript((v) => !v)}>
              {showTranscript ? 'Hide transcript' : 'Show transcript'}
            </button>
            <button
              type="button"
              className="secondary"
              onClick={() => void generate(true)}
              disabled={busy}
            >
              {busy ? 'Regenerating…' : 'Regenerate report'}
            </button>
            <Link to="/progress">See your progress</Link>
            <button type="button" className="link danger-text small" onClick={() => void remove()}>
              Delete interview
            </button>
          </div>
          <p className="muted small">
            Graded by {report.model} · rubric {report.rubric_version}
          </p>

          {showTranscript && interview && (
            <section className="card stack-sm" aria-label="Transcript">
              {interview.turns.map((t) => (
                <p key={t.seq}>
                  <strong>{t.speaker === 'interviewer' ? 'Interviewer' : 'You'}:</strong> {t.text}
                </p>
              ))}
            </section>
          )}
        </>
      )}
    </div>
  )
}
