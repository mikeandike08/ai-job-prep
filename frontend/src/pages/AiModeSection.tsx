import { useCallback, useEffect, useState } from 'react'
import { type LocalStatus, type Preset, type PullProgress, api, pullModel } from '../api/client'

const PRESETS: { value: Preset; label: string; cost: string; hint: string }[] = [
  {
    value: 'best',
    label: 'Best',
    cost: 'Uses your API key',
    hint: 'Claude does everything: company research, the interview, and grading.',
  },
  {
    value: 'hybrid',
    label: 'Hybrid',
    cost: 'A few cents per interview',
    hint: 'The conversation runs on your computer; Claude researches the company and grades.',
  },
  {
    value: 'free',
    label: 'Free',
    cost: '$0, fully private',
    hint: 'Everything runs on your computer. No company research; weaker interviewer and less consistent grading.',
  },
]

function pct(p: PullProgress | null) {
  if (!p?.total || !p.completed) return null
  return Math.round((p.completed / p.total) * 100)
}

/** Choose between Claude and a free local model (Ollama). Vault: Systems/Free Mode.md */
export function AiModeSection({ onChange }: { onChange?: () => void }) {
  const [status, setStatus] = useState<LocalStatus | null>(null)
  const [preset, setPreset] = useState<Preset>('best')
  const [localModel, setLocalModel] = useState('')
  const [pulling, setPulling] = useState<string | null>(null)
  const [progress, setProgress] = useState<PullProgress | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  const applyStatus = useCallback((s: LocalStatus) => {
    setStatus(s)
    if (s.preset) setPreset(s.preset)
    setLocalModel((m) => m || s.installed[0] || '')
  }, [])
  const showError = useCallback((e: Error) => setError(e.message), [])
  const refresh = useCallback(
    () => api.localStatus().then(applyStatus, showError),
    [applyStatus, showError],
  )

  useEffect(() => {
    api.localStatus().then(applyStatus, showError)
  }, [applyStatus, showError])

  async function download(tag: string) {
    setPulling(tag)
    setProgress(null)
    setError(null)
    try {
      await pullModel(tag, setProgress)
      setLocalModel(tag)
      await refresh()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPulling(null)
    }
  }

  async function apply() {
    setError(null)
    setSaved(false)
    try {
      await api.setPreset(preset, preset === 'best' ? undefined : localModel)
      setSaved(true)
      await refresh()
      onChange?.()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const needsLocal = preset !== 'best'
  const canApply = !needsLocal || (status?.running && status.installed.includes(localModel))

  return (
    <section className="card stack" aria-labelledby="mode-heading">
      <h2 id="mode-heading">AI mode</h2>
      <fieldset className="choices">
        <legend className="visually-hidden">AI mode</legend>
        {PRESETS.map((p) => (
          <label key={p.value} className={`choice ${preset === p.value ? 'on' : ''}`}>
            <input
              type="radio"
              name="preset"
              value={p.value}
              checked={preset === p.value}
              onChange={() => {
                setPreset(p.value)
                setSaved(false)
              }}
            />
            <strong>{p.label}</strong>
            <span className="small">{p.cost}</span>
            <span className="muted small">{p.hint}</span>
          </label>
        ))}
      </fieldset>

      {needsLocal && status && (
        <div className="stack-sm" data-testid="local-setup">
          {!status.running ? (
            <p className="warn-text">
              Hybrid and Free need Ollama, a free app that runs AI models on your computer, and it
              isn't running. Install it from{' '}
              <a href="https://ollama.com/download" target="_blank" rel="noreferrer">
                ollama.com/download
              </a>
              , open it, then{' '}
              <button type="button" className="link" onClick={() => void refresh()}>
                check again
              </button>
              .
            </p>
          ) : (
            <>
              <p className="muted small">
                Your computer: {status.ram_gb ? `${status.ram_gb} GB memory` : 'memory unknown'}.{' '}
                {status.tier_note}
              </p>
              {status.installed.length > 0 && (
                <div className="field">
                  <label htmlFor="local-model">Local model</label>
                  <select
                    id="local-model"
                    value={localModel}
                    onChange={(e) => {
                      setLocalModel(e.target.value)
                      setSaved(false)
                    }}
                  >
                    {status.installed.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <ul className="list">
                {status.suggested.map((m) => {
                  const have = status.installed.includes(m.tag)
                  return (
                    <li key={m.tag} className="row center">
                      <span>
                        {m.label} <span className="muted small">· {m.size_gb} GB</span>
                      </span>
                      {have ? (
                        <span className="pill ok">Installed</span>
                      ) : (
                        <button
                          type="button"
                          className="secondary"
                          disabled={pulling !== null}
                          onClick={() => void download(m.tag)}
                        >
                          {pulling === m.tag
                            ? `Downloading${pct(progress) !== null ? ` ${pct(progress)}%` : '…'}`
                            : 'Download'}
                        </button>
                      )}
                    </li>
                  )
                })}
              </ul>
            </>
          )}
        </div>
      )}

      <div className="row center">
        <button type="button" onClick={() => void apply()} disabled={!canApply}>
          Use {PRESETS.find((p) => p.value === preset)?.label}
        </button>
        {saved && <span className="ok-text">Saved</span>}
      </div>
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </section>
  )
}
