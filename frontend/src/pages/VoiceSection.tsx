import { useEffect, useState } from 'react'
import {
  type VoiceOption,
  type VoiceSettings,
  type VoiceStatus,
  api,
  speak,
  streamProgress,
} from '../api/client'

/** Settings → Voice: install/start the local voice services and pick a voice. */
export function VoiceSection() {
  const [status, setStatus] = useState<VoiceStatus | null>(null)
  const [settings, setSettings] = useState<VoiceSettings | null>(null)
  const [voices, setVoices] = useState<VoiceOption[]>([])
  const [installing, setInstalling] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  const ready = !!status && status.tts_installed && status.stt_downloaded

  useEffect(() => {
    api.voiceStatus().then(setStatus, (e: Error) => setError(e.message))
    api.voiceSettings().then(setSettings, () => {})
  }, [])

  useEffect(() => {
    if (ready) api.voices().then(setVoices, () => {})
  }, [ready])

  async function install() {
    setError(null)
    setInstalling('Starting…')
    try {
      await streamProgress('/api/voice/install', (p) => p.status && setInstalling(p.status))
      setStatus(await api.voiceStatus())
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setInstalling(null)
    }
  }

  async function save(next: VoiceSettings) {
    setSettings(next)
    setSaved(false)
    try {
      await api.setVoiceSettings(next)
      setSaved(true)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function preview() {
    if (!settings) return
    setError(null)
    try {
      await api.setVoiceSettings(settings)
      const blob = await speak("Hi, I'm your interviewer. Tell me about a project you're proud of.")
      const url = URL.createObjectURL(blob)
      const audio = new Audio(url)
      audio.onended = () => URL.revokeObjectURL(url)
      await audio.play()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section className="card stack" aria-labelledby="voice-heading">
      <h2 id="voice-heading">Voice</h2>
      <p className="muted">
        The interviewer speaks with a local voice (Kokoro) and listens with local speech recognition
        (Whisper). Both run on your computer, so your audio never leaves it.
      </p>

      {status && !ready && (
        <div className="stack-sm">
          <p>
            Voice isn’t set up yet. Setup downloads about 1.8 GB (speech engine, voice model and
            speech recognition model) and takes a few minutes.
          </p>
          <div className="row center">
            <button type="button" onClick={() => void install()} disabled={installing !== null}>
              {installing ? 'Setting up…' : 'Set up voice'}
            </button>
            {installing && <span className="muted small">{installing}</span>}
          </div>
        </div>
      )}

      {ready && settings && (
        <div className="stack-sm">
          <p className="small">
            <span className={`pill ${status.tts_running ? 'ok' : ''}`}>
              {status.tts_running ? 'Voice ready' : 'Voice installed (starts when needed)'}
            </span>
          </p>
          <div className="row">
            <div className="field">
              <label htmlFor="voice">Interviewer voice</label>
              <select
                id="voice"
                value={settings.voice}
                onChange={(e) => void save({ ...settings, voice: e.target.value })}
              >
                {(voices.length ? voices : [{ id: settings.voice, grade: null }]).map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.id}
                    {v.grade ? ` (quality ${v.grade})` : ''}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="speed">Speaking speed: {settings.speech_speed.toFixed(1)}×</label>
              <input
                id="speed"
                type="range"
                min={0.7}
                max={1.4}
                step={0.1}
                value={settings.speech_speed}
                onChange={(e) => setSettings({ ...settings, speech_speed: +e.target.value })}
                onMouseUp={() => void save(settings)}
                onKeyUp={() => void save(settings)}
              />
            </div>
          </div>
          <div>
            <button type="button" className="secondary" onClick={() => void preview()}>
              Preview voice
            </button>
          </div>
          <fieldset className="choices">
            <legend>When you answer</legend>
            {(
              [
                ['auto', 'Hands-free', 'Listens after each question and stops when you pause.'],
                ['push_to_talk', 'Click to answer', 'You click to start and “I’m done” to finish.'],
              ] as const
            ).map(([value, label, hint]) => (
              <label key={value} className={`choice ${settings.stt_mode === value ? 'on' : ''}`}>
                <input
                  type="radio"
                  name="stt_mode"
                  checked={settings.stt_mode === value}
                  onChange={() => void save({ ...settings, stt_mode: value })}
                />
                <strong>{label}</strong>
                <span className="muted small">{hint}</span>
              </label>
            ))}
          </fieldset>
          <label className="row center small">
            <input
              type="checkbox"
              checked={settings.record_audio_default}
              onChange={(e) => void save({ ...settings, record_audio_default: e.target.checked })}
            />
            Save recordings of my answers by default (kept on this computer only)
          </label>
          <label className="row center small">
            <input
              type="checkbox"
              checked={settings.review_transcript}
              onChange={(e) => void save({ ...settings, review_transcript: e.target.checked })}
            />
            Let me review and edit each spoken answer before it’s sent
          </label>
          {saved && <span className="ok-text small">Saved</span>}
        </div>
      )}
      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </section>
  )
}
