import { type ChangeEvent, useEffect, useState } from 'react'
import { type Resume, api } from '../api/client'

export function ResumePage() {
  const [resume, setResume] = useState<Resume | null | undefined>(undefined)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.activeResume().then(setResume, (e: Error) => setError(e.message))
  }, [])

  async function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      setResume(await api.uploadResume(file))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const p = resume?.parsed_profile

  return (
    <div className="stack">
      <h1>Your resume</h1>
      <p className="muted">
        The interviewer asks about the projects and roles on your resume. Upload a PDF, DOCX, TXT or
        MD file (5 MB max). Uploading a new one replaces the old one.
      </p>

      <div className="card stack">
        <label className="button file-button">
          {busy ? 'Reading your resume…' : resume ? 'Upload a new resume' : 'Upload resume'}
          <input
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={onFile}
            disabled={busy}
            aria-label="Resume file"
            className="visually-hidden"
          />
        </label>
        {error && (
          <p role="alert" className="error-text">
            {error}
          </p>
        )}
        {resume && <p className="muted small">Current file: {resume.file_name}</p>}
      </div>

      {p && (
        <div className="card stack" data-testid="profile">
          <div>
            <h2>{p.name || 'Your profile'}</h2>
            <p className="muted">
              {p.headline} {p.seniority && <span className="pill">{p.seniority}</span>}
            </p>
          </div>
          {p.skills.length > 0 && (
            <div className="chips">
              {p.skills.map((s) => (
                <span key={s} className="chip">
                  {s}
                </span>
              ))}
            </div>
          )}
          {p.experience.length > 0 && (
            <div className="stack-sm">
              <h3>Experience</h3>
              {p.experience.map((x, i) => (
                <div key={i}>
                  <strong>{x.title}</strong> · {x.company}{' '}
                  <span className="muted small">{x.dates}</span>
                  <ul>
                    {x.highlights.map((h, j) => (
                      <li key={j}>{h}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
          {p.projects.length > 0 && (
            <div className="stack-sm">
              <h3>Projects</h3>
              {p.projects.map((x, i) => (
                <p key={i}>
                  <strong>{x.name}</strong>: {x.description}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
