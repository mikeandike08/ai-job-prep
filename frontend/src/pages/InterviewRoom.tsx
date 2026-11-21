import { type FormEvent, type KeyboardEvent, useCallback, useEffect, useRef, useState, useMemo } from 'react'
import { Link, useParams } from 'react-router'
import {
  type BoardElement,
  type Clock,
  type CodeLanguage,
  type CodingProblem,
  type DesignProblem,
  type Interview,
  type Turn,
  type VoiceSettings,
  api,
  speak,
  interviewSocketUrl,
  isDesignProblem,
  typeLabel,
} from '../api/client'
import { starterCode } from '../components/codeLanguages'
import { DesignPanel } from '../components/DesignPanel'
import { CallButton } from '../components/call/CallButton'
import {
  CameraIcon,
  CaptionsIcon,
  ChatIcon,
  EndIcon,
  MicIcon,
  SpeakerIcon,
  StopIcon,
} from '../components/call/icons'
import { MeetingChat } from '../components/call/MeetingChat'
import { ParticipantTile } from '../components/call/ParticipantTile'
import { useCamera } from '../components/call/useCamera'
import { ProblemPanel } from '../components/ProblemPanel'
import type { CompareMode } from '../runner/compare'
import { RUNNABLE, type RunLanguage } from '../runner/protocol'
import { type RunOutcome, type RunSummary, SandboxRunner, summarize } from '../runner/runner'
import { type RecorderEvents, useRecorder } from '../voice/useRecorder'
import { StreamingTranscript } from '../voice/streamingTranscript'
import { splitFirstSentence } from '../voice/firstClause'
import { type Synth, useSpeechQueue } from '../voice/useSpeechQueue'
import { browserVoice, browserVoiceDownloaded, browserVoiceSupported } from '../voice/browser/engine'
import { useAccount, useHosted } from '../account'
import { boardKey, liveElements } from '../whiteboard/board'

type ServerMsg =
  | { type: 'history'; interview: Interview; turns: Turn[]; clock: Clock | null }
  | { type: 'status'; message: string }
  | { type: 'interviewer'; name: string }
  | { type: 'problem'; problem: CodingProblem | DesignProblem }
  | {
      type: 'verify'
      language: 'python'
      code: string
      function: string
      compare: CompareMode
      tests: { args: unknown[]; expected: unknown }[]
    }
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

  // Coding
  const [problem, setProblem] = useState<CodingProblem | null>(null)
  const [codeLang, setCodeLang] = useState<CodeLanguage>('python')
  const [code, setCode] = useState('')
  const [lastSent, setLastSent] = useState<{ lang: CodeLanguage; code: string } | null>(null)
  // Sandbox runs (Python via Pyodide, JS/TS in a worker)
  const runner = useRef<SandboxRunner | null>(null)
  const getRunner = () => (runner.current ??= new SandboxRunner())
  useEffect(() => () => runner.current?.dispose(), [])
  const [tests, setTests] = useState<{
    function: string
    compare: CompareMode
    params: string[]
    tests: { args: unknown[]; expected: unknown; visible: boolean }[]
  } | null>(null)
  const [running, setRunning] = useState(false)
  const [runStatus, setRunStatus] = useState<string | null>(null)
  const [run, setRun] = useState<RunOutcome | null>(null)
  const [runUnsent, setRunUnsent] = useState(false)
  // The latest run's summary, and the code it ran, until it's sent with an answer.
  const pendingRun = useRef<{ summary: RunSummary; lang: CodeLanguage; code: string } | null>(null)

  // System design whiteboard. The board itself lives in Excalidraw; we keep the latest
  // elements and a key that changes on every edit, to know when the interviewer is behind.
  const design = interview?.type === 'system_design'
  const [designProblem, setDesignProblem] = useState<DesignProblem | null>(null)
  const board = useRef<BoardElement[]>([])
  const [boardInitial, setBoardInitial] = useState<BoardElement[] | null>(null)
  const [boardVer, setBoardVer] = useState('')
  const [boardSent, setBoardSent] = useState('')
  const boardDirty = design && boardVer !== boardSent
  const boardStorageKey = `jobprep.board.${id}`
  const saveTimer = useRef<number | undefined>(undefined)
  const onBoard = useCallback(
    (els: BoardElement[]) => {
      board.current = els
      setBoardVer(boardKey(liveElements(els)))
      window.clearTimeout(saveTimer.current)
      saveTimer.current = window.setTimeout(() => {
        try {
          localStorage.setItem(boardStorageKey, JSON.stringify(liveElements(els)))
        } catch {
          // storage full or unavailable: the board still works, it just won't survive a reload
        }
      }, 800)
    },
    [boardStorageKey],
  )
  useEffect(() => () => window.clearTimeout(saveTimer.current), [])

  const codeLangRef = useRef<CodeLanguage>('python')
  useEffect(() => {
    codeLangRef.current = codeLang
  }, [codeLang])
  const storageKey = `jobprep.code.${id}`
  const coding = !!interview?.include_coding
  const starterFor = useCallback(
    (lang: CodeLanguage, p: CodingProblem | null = problem) => p?.starters?.[lang] ?? starterCode(lang),
    [problem],
  )
  const codeDirty =
    coding &&
    code.trim() !== '' &&
    code.trim() !== starterFor(codeLang).trim() &&
    (lastSent?.code !== code || lastSent?.lang !== codeLang)

  useEffect(() => {
    if (!coding) return
    try {
      localStorage.setItem(storageKey, JSON.stringify({ lang: codeLang, code }))
    } catch {
      // storage unavailable: the editor still works, it just won't survive a reload
    }
  }, [coding, storageKey, codeLang, code])

  // Voice
  const [voiceReady, setVoiceReady] = useState(false)
  const [voiceOn, setVoiceOn] = useState(false)
  const [captions, setCaptions] = useState(true)
  const [typing, setTyping] = useState(false)
  const [voiceSettings, setVoiceSettings] = useState<VoiceSettings | null>(null)
  const [transcribing, setTranscribing] = useState(false)
  // "Review before sending": the transcript waits in the composer, with its recording.
  const [review, setReview] = useState<{ audioRef: string | null } | null>(null)
  // Hosted app: speech and recognition run in the browser (voice/browser), not on the server.
  const hosted = useHosted()
  const voiceSettingsRef = useRef<VoiceSettings | null>(null)
  useEffect(() => {
    voiceSettingsRef.current = voiceSettings
  }, [voiceSettings])
  // The first sentence can arrive before the user's voice settings have loaded: wait for them
  // so it's spoken in their chosen voice, not the default.
  const settingsLoad = useRef<Promise<VoiceSettings | null>>(Promise.resolve(null))
  const browserSynth = useCallback<Synth>(async (text, signal) => {
    const v = voiceSettingsRef.current ?? (await settingsLoad.current)
    return browserVoice.speak(
      text,
      { voice: v?.voice ?? 'af_heart', speed: v?.speech_speed ?? 1 },
      signal,
    )
  }, [])
  const speech = useSpeechQueue(voiceOn, (m) => setError(m), hosted ? browserSynth : undefined)
  const voiceOnRef = useRef(voiceOn)
  const firstOfTurn = useRef(true)
  // Call layout (vault: Next Round Plan § D)
  const [chatOpen, setChatOpen] = useState(true)
  const camera = useCamera()
  const { me } = useAccount()
  const [resumeName, setResumeName] = useState<string | null>(null)
  useEffect(() => {
    api.activeResume().then((r) => setResumeName(r?.parsed_profile?.name || null), () => {})
  }, [])
  const selfName = me.user?.name || resumeName || 'You'
  const enqueueRef = useRef(speech.enqueue)
  useEffect(() => {
    voiceOnRef.current = voiceOn
    enqueueRef.current = speech.enqueue
  }, [voiceOn, speech.enqueue])

  useEffect(() => {
    settingsLoad.current = api.voiceSettings().then(
      (s) => {
        setVoiceSettings(s)
        return s
      },
      () => null,
    )
    if (hosted) {
      // Only if this browser already downloaded the voice (Settings -> Voice); then warm it
      // up from the cache so the first question isn't delayed.
      if (!browserVoiceSupported()) return
      void browserVoiceDownloaded().then((ready) => {
        setVoiceReady(ready)
        setVoiceOn(ready)
        // Warm up: the first synthesis compiles the model's kernels; do it now, not on Q1.
        if (ready)
          browserVoice
            .load()
            .then(() => settingsLoad.current)
            .then((v) =>
              browserVoice.speak('Okay.', { voice: v?.voice ?? 'af_heart', speed: 1 }),
            )
            .catch((e: Error) => setError(e.message))
      })
      return
    }
    api.voiceStatus().then(
      (s) => {
        const ready = s.tts_installed && s.stt_downloaded
        setVoiceReady(ready)
        setVoiceOn(ready)
        if (!ready) return
        // Start (if needed) and warm the voice service, so the first question isn't a
        // cold start. The result is discarded.
        const warm = s.tts_running ? Promise.resolve() : api.startVoice().then(() => undefined)
        void warm.then(() => speak('Okay.')).catch(() => {})
      },
      () => {},
    )
  }, [hosted])

  const send = useCallback((payload: object) => {
    ws.current?.send(JSON.stringify(payload))
  }, [])

  const sendAnswer = useCallback(
    (text: string, audioRef: string | null = null) => {
      setError(null)
      const withCode = codeDirty ? { language: codeLang, content: code } : null
      // Attach the latest test run if it ran exactly the code being discussed.
      const p = pendingRun.current
      const runToSend = p && p.lang === codeLang && p.code === code ? p.summary : null
      const boardToSend = boardDirty ? liveElements(board.current) : null
      if (!text && !withCode && !runToSend && !boardToSend) return
      pendingRun.current = null
      setRunUnsent(false)
      setTurns((t) => [
        ...t,
        {
          seq: t.length,
          speaker: 'candidate',
          text,
          created_at: new Date().toISOString(),
          code_snapshot: withCode?.content ?? null,
          code_language: withCode?.language ?? null,
          diagram: boardToSend,
        },
      ])
      if (withCode) setLastSent({ lang: codeLang, code })
      if (boardToSend) setBoardSent(boardVer)
      setPhase('interviewer')
      send({
        type: 'answer',
        text,
        audio_ref: audioRef,
        code: withCode,
        run: runToSend,
        ...(boardToSend ? { diagram: boardToSend } : {}),
      })
    },
    [send, codeDirty, codeLang, code, boardDirty, boardVer],
  )

  // Transcribe while speaking: each piece of the answer is transcribed as soon as it's cut
  // (at a pause), so when the candidate stops only the last few seconds are left.
  const [liveText, setLiveText] = useState('')
  const transcript = useRef<StreamingTranscript | null>(null)
  const fullRecording = useRef<{ promise: Promise<Blob>; resolve: (b: Blob) => void } | null>(null)
  const recordsAudio = !hosted && !!interview?.record_audio
  const getFull = () => {
    if (!fullRecording.current) {
      let resolve!: (b: Blob) => void
      const promise = new Promise<Blob>((r) => (resolve = r))
      fullRecording.current = { promise, resolve }
    }
    return fullRecording.current
  }

  const finishAnswer = useCallback(
    async (t: StreamingTranscript) => {
      setTranscribing(true)
      try {
        const text = await t.finished()
        // Browser voice: the recording never leaves the device, so there's nothing to keep.
        const full = recordsAudio ? await getFull().promise : null
        const audio_ref =
          full && full.size > 0 ? (await api.saveRecording(id, full)).audio_ref : null
        if (!text.trim()) setError("I didn't catch that. Try again, or type your answer.")
        else if (voiceSettings?.review_transcript || t.failed) {
          // A piece that couldn't be transcribed leaves a gap: let them check it first.
          setDraft(text.trim())
          setReview({ audioRef: audio_ref })
        } else sendAnswer(text.trim(), audio_ref)
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setTranscribing(false)
        setLiveText('')
        fullRecording.current = null
      }
    },
    [id, sendAnswer, voiceSettings, recordsAudio],
  )

  const recorderEvents = useMemo<RecorderEvents>(
    () => ({
      onSegment: (audio, index, last) => {
        if (index === 0 || !transcript.current) {
          transcript.current = new StreamingTranscript(
            (piece, previous) =>
              hosted
                ? browserVoice.transcribe(piece)
                : api.transcribe(id, piece, { save: false, previous }).then((r) => r.text),
            setLiveText,
          )
        }
        transcript.current.add(audio, index, last)
        if (last) void finishAnswer(transcript.current)
      },
      onDone: (full) => getFull().resolve(full),
    }),
    [hosted, id, finishAnswer],
  )

  // While coding or drawing, hands-free listening would cut people off mid-thought:
  // use click-to-talk.
  const micMode = coding || design ? 'push_to_talk' : (voiceSettings?.stt_mode ?? 'auto')
  const mic = useRecorder(micMode, recorderEvents)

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
          if (isDesignProblem(msg.interview.problem)) setDesignProblem(msg.interview.problem)
          else setProblem(msg.interview.problem)
          if (msg.interview.type === 'system_design') {
            const lastBoard = [...msg.turns].reverse().find((t) => t.diagram != null)?.diagram ?? []
            let unsent: BoardElement[] | null = null
            try {
              unsent = JSON.parse(localStorage.getItem(`jobprep.board.${id}`) ?? 'null')
            } catch {
              unsent = null
            }
            const start = Array.isArray(unsent) ? unsent : lastBoard
            board.current = start
            setBoardInitial(start)
            setBoardVer(boardKey(start))
            setBoardSent(boardKey(lastBoard))
          }
          if (msg.interview.include_coding && !isDesignProblem(msg.interview.problem)) {
            const last = [...msg.turns].reverse().find((t) => t.code_snapshot != null)
            let saved: { lang: CodeLanguage; code: string } | null = null
            try {
              saved = JSON.parse(localStorage.getItem(`jobprep.code.${id}`) ?? 'null')
            } catch {
              saved = null
            }
            const lang = saved?.lang ?? last?.code_language ?? 'python'
            setCodeLang(lang)
            setCode(
              saved?.code ??
                last?.code_snapshot ??
                msg.interview.problem?.starters?.[lang] ??
                starterCode(lang),
            )
            if (last?.code_snapshot != null)
              setLastSent({ lang: last.code_language ?? 'python', code: last.code_snapshot })
          }
          const done = ['completed', 'abandoned'].includes(msg.interview.status)
          const last = msg.turns.at(-1)
          setPhase(
            done
              ? 'ended'
              : msg.turns.length === 0
                ? 'ready'
                : last?.speaker === 'interviewer'
                  ? 'candidate'
                  : 'interviewer',
          )
          break
        }
        case 'interviewer':
          setInterview((i) => (i ? { ...i, interviewer_name: msg.name } : i))
          break
        case 'status':
          setStatus(msg.message)
          setPhase('interviewer')
          break
        case 'verify': {
          // Check a generated problem: run its reference solution against its own tests.
          const verify = msg
          void getRunner()
            .run(
              {
                language: 'python',
                code: verify.code,
                fn: verify.function,
                params: [],
                tests: verify.tests,
                compare: verify.compare,
                timeoutMs: 10_000,
              },
              (m) => setStatus(m),
            )
            .then((r) =>
              ws.current?.send(
                JSON.stringify({
                  type: 'verify_result',
                  passed: r.passed,
                  total: r.total,
                  error: r.fatal ?? summarize(r).failures[0]?.error ?? '',
                }),
              ),
            )
          break
        }
        case 'problem': {
          const incoming = msg.problem
          if (isDesignProblem(incoming)) {
            setDesignProblem(incoming)
            break
          }
          setProblem(incoming)
          // Replace the placeholder comment with the problem's function stub.
          setCode((c) => {
            const lang = codeLangRef.current
            return c.trim() === '' || c.trim() === starterCode(lang).trim()
              ? (incoming.starters?.[lang] ?? c)
              : c
          })
          break
        }
        case 'delta':
          setStatus(null)
          setStreaming((s) => s + msg.text)
          break
        case 'sentence':
          if (voiceOnRef.current) {
            // Speak a long first sentence in two parts so audio starts sooner.
            const parts = firstOfTurn.current ? splitFirstSentence(msg.text) : [msg.text]
            parts.forEach((p) => enqueueRef.current(p))
          }
          firstOfTurn.current = false
          break
        case 'turn':
          firstOfTurn.current = true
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

  // Auto mode: start listening once the interviewer has finished speaking.
  const canAnswer = phase === 'candidate' && !speech.speaking && !transcribing
  useEffect(() => {
    if (
      voiceOn &&
      !typing &&
      !review &&
      canAnswer &&
      micMode === 'auto' &&
      mic.state === 'idle'
    ) {
      void mic.start()
    }
  }, [voiceOn, typing, review, canAnswer, micMode, mic])

  useEffect(() => {
    if (phase === 'ended' || phase === 'closed') {
      mic.cancel()
      speech.stop()
    }
  }, [phase, mic, speech])

  function start() {
    setError(null)
    setPhase('interviewer')
    send({ type: 'start', can_verify: typeof Worker !== 'undefined' })
  }

  function changeLanguage(lang: CodeLanguage) {
    // Swap the stub if they haven't written anything yet.
    if (code.trim() === '' || code.trim() === starterFor(codeLang).trim()) setCode(starterFor(lang))
    setCodeLang(lang)
  }

  // Load the tests once the problem is known and the interview has begun.
  useEffect(() => {
    if (!problem || phase === 'ready' || phase === 'connecting' || tests) return
    fetch(`/api/interviews/${id}/tests`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setTests, () => {})
  }, [problem, phase, tests, id])

  const canRun = !!tests && RUNNABLE.includes(codeLang)

  async function runTests() {
    if (!tests || !canRun) return
    setRunning(true)
    setRunStatus('Starting…')
    const ranCode = code
    const ranLang = codeLang
    try {
      const outcome = await getRunner().run(
        {
          language: ranLang as RunLanguage,
          code: ranCode,
          fn: tests.function,
          params: tests.params,
          tests: tests.tests,
          compare: tests.compare,
        },
        setRunStatus,
      )
      setRun(outcome)
      pendingRun.current = { summary: summarize(outcome), lang: ranLang, code: ranCode }
      setRunUnsent(true)
    } finally {
      setRunning(false)
      setRunStatus(null)
    }
  }

  function sendBoardUpdate() {
    if (phase !== 'candidate' || !boardDirty) return
    mic.cancel()
    sendAnswer('')
  }

  function sendCodeUpdate() {
    if (phase !== 'candidate' || !(codeDirty || pendingRun.current)) return
    mic.cancel()
    sendAnswer('')
  }

  function submit(e?: FormEvent) {
    e?.preventDefault()
    const text = draft.trim()
    if (!text || phase !== 'candidate') return
    setDraft('')
    mic.cancel()
    sendAnswer(text, review?.audioRef ?? null)
    setReview(null)
  }

  function recordAgain() {
    setDraft('')
    setReview(null)
  }

  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  function end() {
    if (window.confirm('End the interview now?')) {
      mic.cancel()
      speech.stop()
      send({ type: 'end' })
    }
  }

  function toggleVoice() {
    if (voiceOn) {
      mic.cancel()
      speech.stop()
    }
    setReview(null)
    setVoiceOn((v) => !v)
  }

  const title = interview
    ? [interview.role_title, interview.company].filter(Boolean).join(' at ') || 'Mock interview'
    : 'Mock interview'
  const live = phase === 'candidate' || phase === 'interviewer'
  const showText = !voiceOn || captions
  const voiceAnswering = voiceOn && !typing && !review
  const showPanel = (coding || design) && phase !== 'connecting' && phase !== 'ready'

  const interviewerName = interview?.interviewer_name || 'Interviewer'
  const interviewerSpeaking =
    speech.speaking || (!voiceOn && phase === 'interviewer' && !!streaming)
  const interviewerStatus =
    phase === 'interviewer' && !streaming && !speech.speaking ? 'thinking…' : undefined
  const recording = mic.state === 'recording' || mic.state === 'listening'
  const lastInterviewerLine = [...turns].reverse().find((t) => t.speaker === 'interviewer')?.text
  // Live captions on the stage: the interviewer's words while they talk, yours while you do.
  const caption =
    voiceOn && captions
      ? recording && liveText
        ? { who: 'You', text: liveText }
        : streaming || speech.speaking
          ? { who: interviewerName, text: streaming || lastInterviewerLine || '' }
          : null
      : null

  const notes = (
    <>
      {status && <p className="muted small">{status}</p>}
      {phase === 'interviewer' && !streaming && !status && (
        <p className="muted small">{interviewerName} is thinking…</p>
      )}
      {speech.speaking && <p className="muted small">{interviewerName} is speaking…</p>}
    </>
  )

  const voiceStatus = live && voiceAnswering && (
    <div className="voice-bar row center" data-testid="voice-bar">
      {mic.state === 'denied' ? (
        <p className="error-text">
          Microphone access was blocked. Allow it in your browser, or{' '}
          <button type="button" className="link" onClick={() => setTyping(true)}>
            type instead
          </button>
          .
        </p>
      ) : mic.state === 'requesting' ? (
        <p className="muted small">
          Waiting for microphone permission… Allow it in your browser to answer by voice.
        </p>
      ) : transcribing ? (
        <p className="muted small" aria-live="polite">
          {liveText ? `${liveText} …` : 'Transcribing your answer…'}
        </p>
      ) : mic.state === 'idle' ? (
        <span className="muted small">
          {phase === 'interviewer' || speech.speaking
            ? 'Wait for the question…'
            : 'Press Start answering when you’re ready.'}
        </span>
      ) : (
        <>
          <span className="mic-level" aria-hidden>
            <span style={{ transform: `scaleX(${mic.level})` }} />
          </span>
          <span className="small live-caption" aria-live="polite">
            {liveText || (mic.state === 'listening' ? 'Listening…' : 'Recording…')}
          </span>
        </>
      )}
      {mic.state !== 'denied' && (
        <button type="button" className="link small" onClick={() => setTyping(true)}>
          Type instead
        </button>
      )}
    </div>
  )

  const composer = live && !voiceAnswering && (
    <form className="composer" onSubmit={submit}>
      {review && (
        <p className="muted small composer-note">
          Here’s what I heard. Fix anything that’s wrong, then send.
        </p>
      )}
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
        autoFocus={!!review}
      />
      <div className="stack-sm">
        <button type="submit" disabled={phase !== 'candidate' || !draft.trim()}>
          Send
        </button>
        {review && (
          <button type="button" className="link small" onClick={recordAgain}>
            Record again
          </button>
        )}
        {voiceOn && typing && !review && (
          <button type="button" className="link small" onClick={() => setTyping(false)}>
            Use voice
          </button>
        )}
      </div>
    </form>
  )

  const interviewerTile = (size: 'large' | 'small') => (
    <ParticipantTile
      name={interviewerName}
      role="Interviewer"
      speaking={interviewerSpeaking}
      status={interviewerStatus}
      size={size}
    />
  )
  const selfTile = (size: 'pip' | 'small') => (
    <ParticipantTile
      name={selfName}
      role="You"
      speaking={recording && mic.level > 0.15}
      level={recording ? mic.level : 0}
      video={camera.stream}
      mirror
      size={size}
    />
  )

  const workPanel = showPanel ? (
    design ? (
      <DesignPanel
        problem={designProblem}
        initialBoard={boardInitial}
        onBoard={onBoard}
        onSendUpdate={sendBoardUpdate}
        canSend={phase === 'candidate'}
        dirty={boardDirty}
        disabled={phase === 'ended' || phase === 'closed'}
      />
    ) : (
      <ProblemPanel
        problem={problem}
        language={codeLang}
        code={code}
        onLanguage={changeLanguage}
        onCode={setCode}
        onSendUpdate={sendCodeUpdate}
        canSend={phase === 'candidate'}
        dirty={codeDirty || runUnsent}
        disabled={phase === 'ended' || phase === 'closed'}
        canRun={canRun}
        running={running}
        runStatus={runStatus}
        run={run}
        onRun={() => void runTests()}
      />
    )
  ) : null

  return (
    <div className={`call ${showPanel ? 'call-work' : ''} ${chatOpen ? 'chat-open' : ''}`}>
      <header className="call-head">
        <div>
          <h1>{title}</h1>
          {interview && (
            <p className="muted small">
              {typeLabel(interview.type)} · {interview.difficulty} · {interview.planned_minutes} min
              {interview.record_audio && ' · recording your answers'}
            </p>
          )}
        </div>
        {clock && phase !== 'ended' && (
          <span className={`pill ${clock.phase === 'normal' ? '' : 'warn'}`} data-testid="clock">
            {clock.used_min} / {clock.planned_min} min
          </span>
        )}
      </header>

      <div className="call-body">
        <div className="call-main">
          {showPanel ? (
            <div className="work-stage">
              <div className="tile-strip">
                {interviewerTile('small')}
                {selfTile('small')}
              </div>
              {workPanel}
            </div>
          ) : (
            <div className="stage">
              {interviewerTile('large')}
              <div className="pip">{selfTile('pip')}</div>
              {caption && caption.text && (
                <p className="captions" aria-hidden>
                  <strong>{caption.who}:</strong> {caption.text}
                </p>
              )}
            </div>
          )}

          {voiceStatus}
          {camera.error && <p className="warn-text small">{camera.error}</p>}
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
            <div className="card stack call-card">
              <p>
                When you're ready, start the interview. Answer as you would out loud: specific, in
                your own words.{' '}
                {voiceReady
                  ? 'The interviewer will speak, and your microphone will listen for your answer.'
                  : 'Voice isn’t set up yet (Settings → Voice), so you’ll type your answers.'}
              </p>
              <div>
                <button type="button" onClick={start}>
                  Start interview
                </button>
              </div>
            </div>
          )}
          {phase === 'ended' && (
            <div className="card stack call-card">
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

        {chatOpen && (
          <MeetingChat
            turns={turns}
            interviewerName={interviewerName}
            streaming={streaming}
            showInterviewerText={showText}
            notes={notes}
            bottom={bottom}
          >
            {composer || undefined}
          </MeetingChat>
        )}
        {!chatOpen && composer && <div className="floating-composer">{composer}</div>}
      </div>

      {phase !== 'ended' && (
        <nav className="control-bar" aria-label="Call controls">
          {voiceReady && voiceOn && live && voiceAnswering && (
            mic.state === 'idle' || mic.state === 'denied' ? (
              <CallButton
                icon={<MicIcon />}
                label="Start answering"
                variant="primary"
                onClick={() => void mic.start()}
                // After a blocked prompt, pressing it asks for the microphone again.
                disabled={!canAnswer}
              />
            ) : (
              <CallButton icon={<StopIcon />} label="I'm done" variant="primary" onClick={mic.stop} />
            )
          )}
          {voiceReady && (
            <CallButton
              icon={<SpeakerIcon />}
              label={voiceOn ? 'Voice on' : 'Voice off'}
              pressed={voiceOn}
              onClick={toggleVoice}
            />
          )}
          {voiceReady && voiceOn && (
            <CallButton
              icon={<CaptionsIcon />}
              label={`Captions ${captions ? 'on' : 'off'}`}
              pressed={captions}
              onClick={() => setCaptions((c) => !c)}
            />
          )}
          <CallButton
            icon={<CameraIcon />}
            label={camera.on ? 'Camera on' : 'Camera off'}
            pressed={camera.on}
            onClick={() => void camera.toggle()}
          />
          <CallButton
            icon={<ChatIcon />}
            label="Chat"
            pressed={chatOpen}
            controls="meeting-chat"
            onClick={() => setChatOpen((o) => !o)}
          />
          {live && (
            <CallButton icon={<EndIcon />} label="End interview" variant="danger" onClick={end} />
          )}
        </nav>
      )}
    </div>
  )
}
