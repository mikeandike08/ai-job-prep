import { type FormEvent, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { type UsageSummary, api } from '../api/client'
import { MonthBars } from '../components/MonthBars'

const TASK_LABELS: Record<string, string> = {
  resume_parse: 'Resume parsing',
  persona_build: 'Interviewer research',
  interview_plan: 'Interview planning',
  interviewer_turn: 'Live interviewer',
  grade_report: 'Grading & report',
}

const usd = (n: number) => (n < 0.01 && n > 0 ? '<$0.01' : `$${n.toFixed(2)}`)

export function CostsPage() {
  const [data, setData] = useState<UsageSummary | null>(null)
  const [budget, setBudget] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    api.usage().then((d) => {
      setData(d)
      setBudget(d.budget_usd ? String(d.budget_usd) : '')
    }, (e: Error) => setError(e.message))
  }, [])

  async function saveBudget(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      await api.setBudget(budget.trim() ? Number(budget) : null)
      setData(await api.usage())
      setSaved(true)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  if (error && !data)
    return (
      <p role="alert" className="error-text">
        {error}
      </p>
    )
  if (!data) return <p className="muted">Loading…</p>

  return (
    <div className="stack">
      <h1>Costs</h1>
      <p className="muted">
        What your interviews have cost on your Claude API key. Local (free mode) calls cost $0.
        Figures are estimates from token counts; your Claude Console has the exact bill.
      </p>

      <div className="two-col">
        <section className="card" aria-label="This month">
          <p className="muted small">This month</p>
          <p className="hero-number">{usd(data.this_month_usd)}</p>
          {data.budget_usd && (
            <p className={`small ${data.budget_state === 'ok' ? 'muted' : 'warn-text'}`}>
              {data.budget_state === 'over'
                ? `Over your ${usd(data.budget_usd)} monthly budget`
                : `of a ${usd(data.budget_usd)} monthly budget`}
            </p>
          )}
        </section>
        <section className="card" aria-label="Averages">
          <p className="muted small">Average per interview</p>
          <p className="hero-number">
            {data.avg_per_interview_usd !== null ? usd(data.avg_per_interview_usd) : '—'}
          </p>
          <p className="muted small">
            All time {usd(data.all_time_usd)}
            {data.local_calls > 0 && ` · ${data.local_calls} free local calls`}
          </p>
        </section>
      </div>

      <form className="card row center" onSubmit={saveBudget} aria-label="Monthly budget">
        <label htmlFor="budget">Monthly budget (USD)</label>
        <input
          id="budget"
          type="number"
          min={0}
          step="0.5"
          inputMode="decimal"
          placeholder="No budget"
          value={budget}
          onChange={(e) => {
            setBudget(e.target.value)
            setSaved(false)
          }}
          style={{ maxWidth: 140 }}
        />
        <button type="submit" className="secondary">
          Save
        </button>
        {saved && <span className="ok-text small">Saved</span>}
        <span className="muted small">You'll see a warning at 80%.</span>
      </form>

      {data.months.length > 0 && (
        <section className="card stack-sm" aria-labelledby="months-heading">
          <h2 id="months-heading">By month</h2>
          <MonthBars months={data.months.slice(-12)} />
        </section>
      )}

      {data.tasks.length > 0 && (
        <section className="card stack-sm" aria-labelledby="tasks-heading">
          <h2 id="tasks-heading">By part of the interview</h2>
          <table className="rubric">
            <tbody>
              {data.tasks.map((t) => (
                <tr key={t.task}>
                  <th scope="row">{TASK_LABELS[t.task] ?? t.task}</th>
                  <td>{usd(t.cost_usd)}</td>
                  <td className="muted small">{t.calls} calls</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {data.interviews.length > 0 && (
        <section className="card stack-sm" aria-labelledby="iv-heading">
          <h2 id="iv-heading">By interview</h2>
          <table className="rubric">
            <tbody>
              {data.interviews.map((i) => (
                <tr key={i.interview_id}>
                  <th scope="row">
                    <Link to={`/interviews/${i.interview_id}/report`}>{i.label}</Link>
                  </th>
                  <td className="muted small">{new Date(i.date).toLocaleDateString()}</td>
                  <td>{usd(i.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </div>
  )
}
