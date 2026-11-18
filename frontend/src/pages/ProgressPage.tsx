import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { type InterviewType, type ProgressPoint, api, typeLabel } from '../api/client'
import { type DimensionAverage, DimensionBars } from '../components/DimensionBars'
import { ScoreChart } from '../components/ScoreChart'

// Rubric v1 names (backend: jobprep/grading/rubric.py).
const DIMENSION_NAMES: Record<string, string> = {
  star_structure: 'Structure',
  specificity_impact: 'Specificity & impact',
  role_relevance: 'Relevance to the role',
  communication: 'Communication',
  self_awareness: 'Self-awareness',
  technical_depth: 'Technical depth',
  tradeoffs: 'Trade-off reasoning',
  concept_accuracy: 'Technical accuracy',
  design_thinking: 'Design thinking',
  technical_explanation: 'Technical explanation',
  resume_depth: 'Depth on own projects',
  resume_consistency: 'Consistency with resume',
}

type Filter = 'all' | InterviewType

export function ProgressPage() {
  const [points, setPoints] = useState<ProgressPoint[] | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [includePartial, setIncludePartial] = useState(false)
  const [asTable, setAsTable] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.progress().then(setPoints, (e: Error) => setError(e.message))
  }, [])

  const shown = useMemo(
    () =>
      (points ?? []).filter(
        (p) => (filter === 'all' || p.type === filter) && (includePartial || !p.partial),
      ),
    [points, filter, includePartial],
  )

  const graders = new Set(shown.map((p) => p.grader))
  const rubrics = new Set(shown.map((p) => p.rubric_version))

  const averages: DimensionAverage[] = useMemo(() => {
    const acc: Record<string, { sum: number; count: number }> = {}
    for (const p of shown)
      for (const [k, v] of Object.entries(p.scores))
        if (v !== null) {
          acc[k] ??= { sum: 0, count: 0 }
          acc[k].sum += v
          acc[k].count += 1
        }
    return Object.entries(acc)
      .map(([id, { sum, count }]) => ({
        id,
        name: DIMENSION_NAMES[id] ?? id,
        average: sum / count,
        count,
      }))
      .sort((a, b) => a.average - b.average)
  }, [shown])

  if (error)
    return (
      <p role="alert" className="error-text">
        {error}
      </p>
    )
  if (points === null) return <p className="muted">Loading…</p>

  return (
    <div className="stack">
      <h1>Your progress</h1>
      {points.length === 0 ? (
        <div className="card stack">
          <p>No graded interviews yet. Finish an interview to get your first score.</p>
          <p>
            <Link className="button" to="/interviews/new">
              Start a mock interview
            </Link>
          </p>
        </div>
      ) : (
        <>
          <div className="row center filters" role="group" aria-label="Filters">
            <label htmlFor="type-filter" className="small">
              Type
            </label>
            <select
              id="type-filter"
              value={filter}
              onChange={(e) => setFilter(e.target.value as Filter)}
            >
              <option value="all">All types</option>
              <option value="behavioral">Behavioral</option>
              <option value="technical">Technical</option>
              <option value="both">Both</option>
              <option value="coding">Coding</option>
              <option value="system_design">System design</option>
            </select>
            <label className="small row center">
              <input
                type="checkbox"
                checked={includePartial}
                onChange={(e) => setIncludePartial(e.target.checked)}
              />
              Include partial interviews
            </label>
            <button type="button" className="secondary" onClick={() => setAsTable((v) => !v)}>
              {asTable ? 'Show chart' : 'Show as table'}
            </button>
          </div>

          {(graders.size > 1 || rubrics.size > 1) && (
            <p className="pill warn">
              These scores came from {graders.size > 1 ? 'different grading models' : ''}
              {graders.size > 1 && rubrics.size > 1 ? ' and ' : ''}
              {rubrics.size > 1 ? 'different rubric versions' : ''}, so they aren’t directly
              comparable.
            </p>
          )}

          <section className="card stack-sm" aria-labelledby="overall-heading">
            <h2 id="overall-heading">Overall score</h2>
            {shown.length === 0 ? (
              <p className="muted">No interviews match these filters.</p>
            ) : asTable ? (
              <table className="rubric">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Interview</th>
                    <th>Score</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((p) => (
                    <tr key={p.interview_id}>
                      <td>{new Date(p.date).toLocaleDateString()}</td>
                      <td>
                        <Link to={`/interviews/${p.interview_id}/report`}>
                          {[p.role_title, p.company].filter(Boolean).join(' at ') || 'Interview'}
                        </Link>{' '}
                        <span className="muted small">
                          {typeLabel(p.type)} · {p.difficulty}
                          {p.partial && ' · partial'}
                        </span>
                      </td>
                      <td>{Math.round(p.overall_score)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <>
                <ScoreChart points={shown} />
                {shown.some((p) => p.partial) && (
                  <p className="muted small">Hollow dots are partial interviews.</p>
                )}
              </>
            )}
          </section>

          {averages.length > 0 && (
            <section className="card stack-sm" aria-labelledby="areas-heading">
              <h2 id="areas-heading">Average by area</h2>
              <p className="muted small">Weakest areas first, on the 1 to 5 rubric scale.</p>
              <DimensionBars items={averages} />
            </section>
          )}
        </>
      )}
    </div>
  )
}
