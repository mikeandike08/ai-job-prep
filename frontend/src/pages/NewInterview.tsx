import { type FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { type Difficulty, type InterviewType, type Job, type ProblemStyle, api } from '../api/client'

const TYPES: { value: InterviewType; label: string; hint: string }[] = [
  { value: 'behavioral', label: 'Behavioral', hint: 'Past experiences, STAR stories' },
  { value: 'technical', label: 'Technical', hint: 'Your work, the stack, design (spoken)' },
  { value: 'both', label: 'Both', hint: 'A mix, like most real loops' },
  { value: 'coding', label: 'Coding', hint: 'Solve a problem in a shared editor' },
  { value: 'system_design', label: 'System design', hint: 'Design a system on a whiteboard' },
]
// Coding and design rounds need room to work through a problem.
const NEEDS_30 = new Set<InterviewType>(['coding', 'system_design'])
const LENGTHS = [15, 30, 45, 60]
const DIFFICULTIES: Difficulty[] = ['easy', 'medium', 'hard']

function jobLabel(j: Job) {
  return [j.role_title, j.company].filter(Boolean).join(' at ') || 'Untitled job'
}

export function NewInterview() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const linkedType = TYPES.find((t) => t.value === params.get('type'))?.value
  const [jobs, setJobs] = useState<Job[]>([])
  const [jobId, setJobId] = useState<string>('new')
  const [company, setCompany] = useState('')
  const [role, setRole] = useState('')
  const [description, setDescription] = useState('')
  // ?type=coding etc. from the home page's "Practice this" cards.
  const [type, setType] = useState<InterviewType>(linkedType ?? 'both')
  const [minutes, setMinutes] = useState(linkedType && NEEDS_30.has(linkedType) ? 45 : 30)
  const [difficulty, setDifficulty] = useState<Difficulty>('medium')
  const [hasResume, setHasResume] = useState(true)
  const [record, setRecord] = useState(false)
  const [includeCoding, setIncludeCoding] = useState(false)
  const [problemStyle, setProblemStyle] = useState<ProblemStyle>('mix')
  const coding = type === 'coding' || ((type === 'technical' || type === 'both') && includeCoding)
  const design = type === 'system_design'
  const [voiceReady, setVoiceReady] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.jobs().then((js) => {
      setJobs(js)
      if (js.length) setJobId(js[0].id)
    }, () => {})
    api.activeResume().then((r) => setHasResume(!!r), () => {})
    api.voiceStatus().then(
      (s) => setVoiceReady(s.tts_installed && s.stt_downloaded),
      () => {},
    )
    api.voiceSettings().then((v) => setRecord(v.record_audio_default), () => {})
  }, [])

  const selected = jobs.find((j) => j.id === jobId)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      let id = jobId
      if (jobId === 'new') {
        setBusy('Saving the job…')
        const job = await api.createJob({ company, role_title: role, description })
        id = job.id
      }
      setBusy(
        company || selected?.company
          ? 'Researching the company and preparing your interviewer…'
          : 'Preparing your interviewer…',
      )
      const iv = await api.createInterview({
        job_id: id,
        type,
        difficulty,
        planned_minutes: minutes,
        record_audio: voiceReady && record,
        include_coding: (type === 'technical' || type === 'both') && includeCoding,
        problem_style: problemStyle,
      })
      navigate(`/interviews/${iv.id}`)
    } catch (err) {
      setError((err as Error).message)
      setBusy(null)
    }
  }

  const canSubmit = jobId !== 'new' || company.trim() !== '' || description.trim() !== ''

  return (
    <form className="stack" onSubmit={submit}>
      <h1>New mock interview</h1>

      {!hasResume && (
        <p className="card muted">
          Tip: <Link to="/resume">upload your resume</Link> so the interviewer can ask about your
          own projects.
        </p>
      )}

      <section className="card stack" aria-labelledby="job-heading">
        <h2 id="job-heading">The job</h2>
        {jobs.length > 0 && (
          <div className="field">
            <label htmlFor="job">Job</label>
            <select id="job" value={jobId} onChange={(e) => setJobId(e.target.value)}>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {jobLabel(j)}
                </option>
              ))}
              <option value="new">+ A new job…</option>
            </select>
          </div>
        )}
        {jobId === 'new' ? (
          <>
            <div className="row">
              <div className="field grow">
                <label htmlFor="company">Company</label>
                <input
                  id="company"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder="e.g. Stripe"
                />
              </div>
              <div className="field grow">
                <label htmlFor="role">Role</label>
                <input
                  id="role"
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  placeholder="e.g. Backend Engineer"
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="jd">Job description</label>
              <textarea
                id="jd"
                rows={8}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Paste the job description (optional if you gave a company)"
              />
            </div>
          </>
        ) : (
          selected?.has_persona && (
            <p className="small">
              <Link to={`/jobs/${selected.id}/persona`} className="muted">
                View / edit interviewer
              </Link>
            </p>
          )
        )}
      </section>

      <section className="card stack" aria-labelledby="format-heading">
        <h2 id="format-heading">Format</h2>
        <fieldset className="choices">
          <legend>Type</legend>
          {TYPES.map((t) => (
            <label key={t.value} className={`choice ${type === t.value ? 'on' : ''}`}>
              <input
                type="radio"
                name="type"
                value={t.value}
                checked={type === t.value}
                onChange={() => {
                  setType(t.value)
                  if (NEEDS_30.has(t.value) && minutes < 30) setMinutes(45)
                }}
              />
              <strong>{t.label}</strong>
              <span className="muted small">{t.hint}</span>
            </label>
          ))}
        </fieldset>
        <div className="row">
          <div className="field">
            <label htmlFor="length">Length</label>
            <select id="length" value={minutes} onChange={(e) => setMinutes(+e.target.value)}>
              {LENGTHS.filter((m) => !NEEDS_30.has(type) || m >= 30).map((m) => (
                <option key={m} value={m}>
                  {m} minutes
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="difficulty">Difficulty</label>
            <select
              id="difficulty"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as Difficulty)}
            >
              {DIFFICULTIES.map((d) => (
                <option key={d} value={d}>
                  {d[0].toUpperCase() + d.slice(1)}
                </option>
              ))}
            </select>
          </div>
        </div>
        {(type === 'technical' || type === 'both') && (
          <label className="row center small">
            <input
              type="checkbox"
              checked={includeCoding}
              onChange={(e) => {
                setIncludeCoding(e.target.checked)
                if (e.target.checked && minutes < 30) setMinutes(45)
              }}
            />
            Include a coding problem (shared editor; about 40% of the time)
          </label>
        )}
        {design && (
          <div className="field">
            <label htmlFor="design-style">Design prompt</label>
            <select
              id="design-style"
              value={problemStyle}
              onChange={(e) => setProblemStyle(e.target.value as ProblemStyle)}
            >
              <option value="mix">Mix: alternate classic prompts and ones based on this company</option>
              <option value="classic">Classic: a well-known prompt (URL shortener, chat, news feed…)</option>
              <option value="tailored">Tailored: a system this company might actually build</option>
            </select>
          </div>
        )}
        {coding && (
          <div className="field">
            <label htmlFor="problem-style">Coding problem</label>
            <select
              id="problem-style"
              value={problemStyle}
              onChange={(e) => setProblemStyle(e.target.value as ProblemStyle)}
            >
              <option value="mix">Mix: alternate LeetCode classics and company-style problems</option>
              <option value="classic">Classic: a well-known LeetCode problem this company might ask</option>
              <option value="tailored">Tailored: an original problem based on this job</option>
            </select>
          </div>
        )}
        {voiceReady && (
          <label className="row center small">
            <input type="checkbox" checked={record} onChange={(e) => setRecord(e.target.checked)} />
            Save recordings of my spoken answers (kept on this computer only)
          </label>
        )}
      </section>

      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
      <div className="row">
        <button type="submit" disabled={!canSubmit || busy !== null}>
          {busy ?? 'Start interview'}
        </button>
      </div>
    </form>
  )
}
