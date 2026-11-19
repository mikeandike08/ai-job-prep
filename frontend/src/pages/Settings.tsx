import { type FormEvent, useEffect, useState } from 'react'
import { type ApiKeyStatus, type Task, type TaskModels, api } from '../api/client'
import { useHosted } from '../account'
import { ApiKeyHelp } from '../components/ApiKeyGuide'
import { AiModeSection } from './AiModeSection'
import { DataSection } from './DataSection'
import { VoiceSection } from './VoiceSection'

const TASK_LABELS: Record<Task, string> = {
  resume_parse: 'Resume parsing',
  persona_build: 'Interviewer research',
  interview_plan: 'Interview planning',
  interviewer_turn: 'Live interviewer',
  grade_report: 'Grading & report',
}

// Rough per-interview cost guidance lives in the vault (Research/Cost and Free Model Options).
const MODELS = [
  { id: 'claude-opus-5-5', label: 'Claude Opus 5.5 (best)' },
  { id: 'claude-sonnet-5-5', label: 'Claude Sonnet 5.5 (cheaper)' },
  { id: 'claude-haiku-5-5', label: 'Claude Haiku 5.5 (cheapest)' },
]

export function Settings() {
  const [version, setVersion] = useState(0)
  // The hosted app only uses Claude with your key (no local models).
  const hosted = useHosted()
  return (
    <div className="stack">
      <h1>Settings</h1>
      {!hosted && <AiModeSection onChange={() => setVersion((v) => v + 1)} />}
      <ApiKeySection />
      <VoiceSection />
      <ModelsSection key={version} />
      <DataSection />
    </div>
  )
}

function ApiKeySection() {
  const hosted = useHosted()
  const [status, setStatus] = useState<ApiKeyStatus | null>(null)
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    api.apiKeyStatus().then(setStatus, (e: Error) => setError(e.message))
  }, [])

  async function save(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      setStatus(await api.setApiKey(key))
      setKey('')
      setMessage(hosted ? 'Key verified and saved (encrypted).' : 'Key verified and saved to your system keychain.')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    setBusy(true)
    setError(null)
    try {
      await api.deleteApiKey()
      setStatus({ configured: false, masked: null })
      setMessage('Key removed.')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card stack" aria-labelledby="key-heading">
      <h2 id="key-heading">Claude API key</h2>
      <p className="muted">
        The app calls Claude with your own API key from the{' '}
        <a href="https://platform.claude.com" target="_blank" rel="noreferrer">
          Claude Console
        </a>
        . A Claude chat subscription alone doesn't include API access.{' '}
        {hosted
          ? 'The key is encrypted on our server, used only for your own interviews, and never shown again. You pay Anthropic directly.'
          : "The key is stored in your operating system's keychain, never in the app's database."}
      </p>
      {status && !status.configured && <ApiKeyHelp inSettings />}
      {status && (
        <p data-testid="key-status">
          {status.configured ? (
            <>
              <span className="pill ok">Connected</span> <code>{status.masked}</code>
            </>
          ) : (
            <span className="pill warn">No key set</span>
          )}
        </p>
      )}
      <form onSubmit={save} className="row">
        <label htmlFor="api-key" className="visually-hidden">
          API key
        </label>
        <input
          id="api-key"
          type="password"
          autoComplete="off"
          placeholder="sk-ant-…"
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />
        <button type="submit" disabled={busy || key.trim().length < 10}>
          {busy ? 'Checking…' : status?.configured ? 'Replace key' : 'Save key'}
        </button>
        {status?.configured && (
          <button type="button" className="secondary" onClick={remove} disabled={busy}>
            Remove
          </button>
        )}
      </form>
      {message && <p className="ok-text">{message}</p>}
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </section>
  )
}

function ModelsSection() {
  const [models, setModels] = useState<TaskModels | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.taskModels().then(setModels, (e: Error) => setError(e.message))
  }, [])

  async function change(task: Task, model: string) {
    if (!models) return
    try {
      setModels(await api.setTaskModels({ [task]: { ...models[task], model } }))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section className="card stack" aria-labelledby="models-heading">
      <h2 id="models-heading">Models (advanced)</h2>
      <p className="muted">
        Each part of an interview can use a different model. Cheaper Claude models work well for
        the live interviewer; grading is most consistent on the best model.
      </p>
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
      {models && (
        <table>
          <tbody>
            {(Object.keys(TASK_LABELS) as Task[]).map((task) => (
              <tr key={task}>
                <th scope="row">
                  <label htmlFor={`model-${task}`}>{TASK_LABELS[task]}</label>
                </th>
                <td>
                  {models[task].provider === 'ollama' ? (
                    <span id={`model-${task}`} className="muted">
                      Local: {models[task].model}
                    </span>
                  ) : (
                    <select
                      id={`model-${task}`}
                      value={models[task].model}
                      onChange={(e) => change(task, e.target.value)}
                    >
                      {MODELS.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.label}
                        </option>
                      ))}
                    </select>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
