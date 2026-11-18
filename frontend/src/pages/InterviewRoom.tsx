import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { type Clock, type Interview, type Turn, interviewSocketUrl } from '../api/client'

type ServerMsg =
  | { type: 'history'; interview: Interview; turns: Turn[]; clock: Clock | null }
  | { type: 'status'; message: string }
  | { type: 'delta'; text: string }
  | { type: 'sentence'; text: string }
  | { type: 'turn'; turn: Turn; clock: Clock }
  | { type: 'ended'; reason: 'user' | 'time' }
  | { type: 'error'; message: string }

type Phase = 'connecting' | 'ready' | 'interviewer' | 'candidate' | 'ended' | 'closed'

export function InterviewRoom() {
  const { id = '' } = useParams()
  const ws = useRef<WebSocket | null>(null)
  const bottom = useRef<HTMLDivElement | null>(null)
  const [interview, setInterview] = useState<Interview | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [streaming, setStreaming] = useState('')
  const [phase, setPhase] = useState<Phase>('connecting')
  const [status, setStatus] = useState<string | null>(null)
  const [clock, setClock] = useState<Clock | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [draft, setDraft] = useState('')

  useEffect(() => {
    const socket = new WebSocket(interviewSocketUrl(id))
    ws.current = socket
    socket.onmessage = (ev) => {
      const msg = JSON.parse(ev.data) as ServerMsg
      switch (msg.type) {
        case 'history': {
          setInterview(msg.interview)
          setTurns(msg.turns)
          setClock(msg.clock)
          const done = ['completed', 'abandoned'].includes(msg.interview.status)
          const last = msg.turns.at(-1)
          setPhase(
            done ? 'ended' : msg.turns.length === 0 ? 'ready' : last?.speaker === 'interviewer'
              ? 'candidate' : 'interviewer',
          )
          break
        }
        case 'status':
          setStatus(msg.message)
          setPhase('interviewer')
          break
        case 'delta':
          setStatus(null)
          setStreaming((s) => s + msg.text)
          break
        case 'turn':
          setTurns((t) => [...t, msg.turn])
          setStreaming('')
          setClock(msg.clock)
          setPhase((p) => (p === 'ended' ? p : 'candidate'))
          break
        case 'ended':
          setPhase('ended')
          setStatus(null)
          break
        case 'error':
          setError(msg.message)
          setStreaming('')
          setStatus(null)
          setPhase((p) => (p === 'interviewer' ? 'candidate' : p))
          break
      }
    }
    socket.onclose = () => setPhase((p) => (p === 'ended' ? p : 'closed'))
    return () => socket.close()
  }, [id])

  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: 'end' })
  }, [turns, streaming])

  function send(payload: object) {
    ws.current?.send(JSON.stringify(payload))
  }

  function start() {
    setError(null)
    setPhase('interviewer')
    send({ type: 'start' })
  }

  function submit(e?: FormEvent) {
    e?.preventDefault()
    const text = draft.trim()
    if (!text || phase !== 'candidate') return
    setError(null)
    setTurns((t) => [
      ...t,
      { seq: t.length, speaker: 'candidate', text, created_at: new Date().toISOString() },
    ])
    setDraft('')
    setPhase('interviewer')
    send({ type: 'answer', text })
  }

  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  function end() {
    if (window.confirm('End the interview now?')) send({ type: 'end' })
  }

  const title = interview
    ? [interview.role_title, interview.company].filter(Boolean).join(' at ') || 'Mock interview'
    : 'Mock interview'

  return (
    <div className="room">
      <header className="room-head">
        <div>
          <h1>{title}</h1>
          {interview && (
            <p className="muted small">
              {interview.type} · {interview.difficulty} · {interview.planned_minutes} min
            </p>
          )}
        </div>
        <div className="row center">
          {clock && phase !== 'ended' && (
            <span className={`pill ${clock.phase === 'normal' ? '' : 'warn'}`} data-testid="clock">
              {clock.used_min} / {clock.planned_min} min
            </span>
          )}
          {(phase === 'candidate' || phase === 'interviewer') && (
            <button type="button" className="secondary" onClick={end}>
              End interview
            </button>
          )}
        </div>
      </header>

      <div className="transcript" aria-live="polite">
        {turns.map((t) => (
          <div key={`${t.seq}-${t.speaker}`} className={`bubble ${t.speaker}`}>
            <span className="who">{t.speaker === 'interviewer' ? 'Interviewer' : 'You'}</span>
            <p>{t.text}</p>
          </div>
        ))}
        {streaming && (
          <div className="bubble interviewer">
            <span className="who">Interviewer</span>
            <p>{streaming}</p>
          </div>
        )}
        {status && <p className="muted small">{status}</p>}
        {phase === 'interviewer' && !streaming && !status && (
          <p className="muted small">Interviewer is thinking…</p>
        )}
        <div ref={bottom} />
      </div>

      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}

      {phase === 'connecting' && <p className="muted">Connecting…</p>}
      {phase === 'closed' && (
        <p role="alert" className="error-text">
          Lost connection to the app. Reload the page to continue where you left off.
        </p>
      )}
      {phase === 'ready' && (
        <div className="card stack">
          <p>
            When you're ready, start the interview. Answer as you would out loud: specific, in
            your own words. Voice mode is coming soon; for now, type your answers.
          </p>
          <div>
            <button type="button" onClick={start}>
              Start interview
            </button>
          </div>
        </div>
      )}
      {(phase === 'candidate' || phase === 'interviewer') && (
        <form className="composer" onSubmit={submit}>
          <label htmlFor="answer" className="visually-hidden">
            Your answer
          </label>
          <textarea
            id="answer"
            rows={3}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKey}
            placeholder={phase === 'candidate' ? 'Type your answer… (Enter to send)' : ''}
            disabled={phase !== 'candidate'}
          />
          <button type="submit" disabled={phase !== 'candidate' || !draft.trim()}>
            Send
          </button>
        </form>
      )}
      {phase === 'ended' && (
        <div className="card stack">
          <h2>Interview complete</h2>
          <p className="muted">Your transcript is saved. Your feedback report is ready to write.</p>
          <div className="row center">
            <Link className="button" to={`/interviews/${id}/report`}>
              See my report
            </Link>
            <Link to="/">Back home</Link>
          </div>
        </div>
      )}
    </div>
  )
}
