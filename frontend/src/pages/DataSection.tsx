import { useState } from 'react'
import { api } from '../api/client'

/** Settings → Your data: export everything, or delete everything. */
export function DataSection() {
  const [confirming, setConfirming] = useState(false)
  const [typed, setTyped] = useState('')
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function deleteAll() {
    setError(null)
    try {
      await api.deleteAllData()
      setDone(true)
      setConfirming(false)
      setTyped('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section className="card stack" aria-labelledby="data-heading">
      <h2 id="data-heading">Your data</h2>
      <p className="muted">
        Everything is stored on this computer. Export a copy (database, interviewer notes, resumes,
        recordings), or delete it all. Your settings and API key are kept.
      </p>
      <div className="row center">
        <a className="button secondary-link" href="/api/data/export" download>
          Export my data (.zip)
        </a>
        {!confirming && (
          <button type="button" className="secondary danger" onClick={() => setConfirming(true)}>
            Delete all my data…
          </button>
        )}
      </div>
      {confirming && (
        <div className="stack-sm">
          <label htmlFor="confirm-delete" className="small">
            This permanently deletes all interviews, reports, jobs, resumes and recordings. Type
            DELETE to confirm.
          </label>
          <div className="row center">
            <input
              id="confirm-delete"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              autoComplete="off"
              style={{ maxWidth: 160 }}
            />
            <button
              type="button"
              className="danger"
              disabled={typed !== 'DELETE'}
              onClick={() => void deleteAll()}
            >
              Delete everything
            </button>
            <button type="button" className="secondary" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {done && <p className="ok-text">All interview data was deleted.</p>}
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </section>
  )
}
