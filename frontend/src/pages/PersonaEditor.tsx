import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { type Job, type Persona, api } from '../api/client'

export function PersonaEditor() {
  const { jobId = '' } = useParams()
  const [job, setJob] = useState<Job | null>(null)
  const [persona, setPersona] = useState<Persona | null | undefined>(undefined)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.job(jobId).then(setJob, (e: Error) => setError(e.message))
    api.persona(jobId).then((p) => {
      setPersona(p)
      setText(p?.content_md ?? '')
    }, (e: Error) => setError(e.message))
  }, [jobId])

  async function save() {
    setBusy(true)
    setError(null)
    try {
      const p = await api.savePersona(jobId, text)
      setPersona(p)
      setSaved(true)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const title = job ? [job.role_title, job.company].filter(Boolean).join(' at ') : ''

  return (
    <div className="stack">
      <h1>Interviewer notes</h1>
      {title && <p className="muted">{title}</p>}
      <p className="muted small">
        These notes tailor the interviewer to this job. They sit on top of the base interviewer
        rules, which always win if the two conflict.
        {persona?.user_edited && ' You have edited these notes, so they won’t be regenerated.'}
      </p>
      {persona === null && <p>No interviewer has been prepared for this job yet.</p>}
      {persona && (
        <>
          <textarea
            aria-label="Interviewer notes"
            className="mono"
            rows={24}
            value={text}
            onChange={(e) => {
              setText(e.target.value)
              setSaved(false)
            }}
          />
          <div className="row center">
            <button type="button" onClick={save} disabled={busy || text === persona.content_md}>
              {busy ? 'Saving…' : 'Save'}
            </button>
            {saved && <span className="ok-text">Saved</span>}
          </div>
          {persona.research_sources.length > 0 && (
            <div className="stack-sm">
              <h2>Sources</h2>
              <ul>
                {persona.research_sources.map((u) => (
                  <li key={u}>
                    <a href={u} target="_blank" rel="noreferrer">
                      {u}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className="muted small">
            Prepared by {persona.model}
            {persona.provider !== 'anthropic' && ` (${persona.provider})`}
          </p>
        </>
      )}
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </div>
  )
}
