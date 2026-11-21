import { useCallback, useEffect, useRef, useState } from 'react'

export type MicMode = 'auto' | 'push_to_talk'
export type RecorderState = 'idle' | 'requesting' | 'listening' | 'recording' | 'denied'

// Silence detection (auto mode): we start counting silence only after the candidate has
// spoken, and allow a generous pause because people stop to think mid-answer.
const SPEECH_RMS = 0.02
const SILENCE_MS = 2200
const MAX_MS = 4 * 60 * 1000

// Transcribe while speaking (vault: Next Round Plan § A2): the answer is cut into pieces at
// natural pauses, and each piece is transcribed while the candidate keeps talking, so only
// the last few seconds are left when they stop. Short pieces keep that tail short even for
// people who barely pause; each piece gets the text so far as context, so accuracy holds.
export const SEGMENT_PAUSE_MS = 500
export const MIN_SEGMENT_MS = 2000
export const MAX_SEGMENT_MS = 10000

function pickMime(): string | undefined {
  const options = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
  return options.find(
    (m) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(m),
  )
}

export interface RecorderEvents {
  /** A finished piece of the answer, in order. `last` is the piece that ends the answer. */
  onSegment: (audio: Blob, index: number, last: boolean) => void
  /** The whole answer as one recording (only needed for saved recordings; may be empty). */
  onDone: (full: Blob) => void
}

/** Records one answer from the microphone, handing it back in pieces as it goes. */
export function useRecorder(mode: MicMode, events: RecorderEvents) {
  const [state, setState] = useState<RecorderState>('idle')
  const [level, setLevel] = useState(0)
  const stream = useRef<MediaStream | null>(null)
  const full = useRef<MediaRecorder | null>(null)
  const piece = useRef<MediaRecorder | null>(null)
  const ctx = useRef<AudioContext | null>(null)
  const raf = useRef<number | null>(null)
  const cancelled = useRef(false)
  const pieceIndex = useRef(0)
  const finalIndex = useRef<number | null>(null)
  const eventsRef = useRef(events)
  useEffect(() => {
    eventsRef.current = events
  }, [events])

  const cleanup = useCallback(() => {
    if (raf.current) cancelAnimationFrame(raf.current)
    raf.current = null
    stream.current?.getTracks().forEach((t) => t.stop())
    stream.current = null
    void ctx.current?.close().catch(() => {})
    ctx.current = null
    setLevel(0)
  }, [])

  // One recorder per piece: each piece is a complete, independently decodable file.
  const startPiece = useCallback((index: number) => {
    if (!stream.current) return
    const mime = pickMime()
    const rec = new MediaRecorder(stream.current, mime ? { mimeType: mime } : undefined)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
    rec.onstop = () => {
      if (cancelled.current) return
      const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' })
      eventsRef.current.onSegment(blob, index, finalIndex.current === index)
    }
    pieceIndex.current = index
    piece.current = rec
    rec.start(250)
  }, [])

  const stop = useCallback(() => {
    // Stop cutting pieces first: a cut after this point would start a piece nobody waits for.
    if (raf.current) cancelAnimationFrame(raf.current)
    raf.current = null
    finalIndex.current = pieceIndex.current
    const p = piece.current
    if (p && p.state !== 'inactive') p.stop()
    if (full.current && full.current.state !== 'inactive') full.current.stop()
  }, [])

  const start = useCallback(async () => {
    if (full.current?.state === 'recording') return
    setState('requesting')
    cancelled.current = false
    finalIndex.current = null
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      })
    } catch {
      setState('denied')
      return
    }
    const mime = pickMime()
    const rec = new MediaRecorder(stream.current, mime ? { mimeType: mime } : undefined)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
    rec.onstop = () => {
      cleanup()
      setState('idle')
      if (cancelled.current) return
      const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' })
      // Always reported, even when empty, so nothing waits on it forever.
      eventsRef.current.onDone(blob)
    }
    full.current = rec
    rec.start(250)
    let index = 0
    startPiece(index)
    setState(mode === 'auto' ? 'listening' : 'recording')

    // Level meter, silence detection, and cutting pieces at pauses.
    const ac = new AudioContext()
    ctx.current = ac
    const analyser = ac.createAnalyser()
    analyser.fftSize = 1024
    ac.createMediaStreamSource(stream.current).connect(analyser)
    const buf = new Float32Array(analyser.fftSize)
    const startedAt = performance.now()
    let pieceStart = startedAt
    let heardSpeech = false
    let pieceHasSpeech = false
    let silentSince: number | null = null
    const tick = () => {
      analyser.getFloatTimeDomainData(buf)
      let sum = 0
      for (const v of buf) sum += v * v
      const rms = Math.sqrt(sum / buf.length)
      setLevel(Math.min(1, rms * 12))
      const now = performance.now()
      if (rms > SPEECH_RMS) {
        heardSpeech = true
        pieceHasSpeech = true
        silentSince = null
        setState('recording')
      } else if (heardSpeech) {
        silentSince ??= now
        if (mode === 'auto' && now - silentSince > SILENCE_MS) return stop()
      }
      const pieceAge = now - pieceStart
      const pausedLongEnough = silentSince !== null && now - silentSince > SEGMENT_PAUSE_MS
      if (
        pieceHasSpeech &&
        pieceAge > MIN_SEGMENT_MS &&
        (pausedLongEnough || pieceAge > MAX_SEGMENT_MS)
      ) {
        piece.current?.stop()
        index += 1
        startPiece(index)
        pieceStart = now
        pieceHasSpeech = false
      }
      if (now - startedAt > MAX_MS) return stop()
      raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
  }, [mode, cleanup, stop, startPiece])

  const cancel = useCallback(() => {
    cancelled.current = true
    if (piece.current && piece.current.state !== 'inactive') piece.current.stop()
    const rec = full.current
    if (rec && rec.state !== 'inactive') rec.stop()
    else cleanup()
    setState('idle')
  }, [cleanup])

  useEffect(() => cancel, [cancel])

  return { state, level, start, stop, cancel }
}
