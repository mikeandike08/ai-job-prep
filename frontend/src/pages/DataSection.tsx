import { useState } from 'react'
import { api } from '../api/client'
import { useAccount } from '../account'

/** Settings → Your data: export everything, or delete everything. */
export function DataSection() {
  const { me, setMe } = useAccount()
  const hosted = me.mode === 'hosted'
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
        {hosted
          ? 'Export a copy of everything in your account (interviews, reports, interviewer notes, resumes), or delete it all. Your settings and API key are kept.'
          : 'Everything is stored on this computer. Export a copy (database, interviewer notes, resumes, recordings), or delete it all. Your settings and API key are kept.'}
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
      {hosted && <DeleteAccount onDeleted={() => setMe({ ...me, user: null })} />}
    </section>
  )
}

/** Hosted only: close the account and delete everything in it, after the password. */
function DeleteAccount({ onDeleted }: { onDeleted: () => void }) {
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  async function remove() {
    setError(null)
    try {
      await api.deleteAccount(password)
      onDeleted()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (!open) {
    return (
      <p className="small">
        <button type="button" className="link" onClick={() => setOpen(true)}>
          Delete my account…
        </button>
      </p>
    )
  }
  return (
    <div className="stack-sm">
      <label htmlFor="delete-account-password" className="small">
        This deletes your account, every interview and report, your files and your saved API
        key. It can't be undone. Enter your password to confirm.
      </label>
      <div className="row center">
        <input
          id="delete-account-password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          style={{ maxWidth: 240 }}
        />
        <button type="button" className="danger" disabled={!password} onClick={() => void remove()}>
          Delete account
        </button>
        <button type="button" className="secondary" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </div>
  )
}
