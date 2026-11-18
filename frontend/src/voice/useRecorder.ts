import { useCallback, useEffect, useRef, useState } from 'react'

export type MicMode = 'auto' | 'push_to_talk'
export type RecorderState = 'idle' | 'requesting' | 'listening' | 'recording' | 'denied'

// Silence detection (auto mode): we start counting silence only after the candidate has
// spoken, and allow a generous pause because people stop to think mid-answer.
const SPEECH_RMS = 0.02
const SILENCE_MS = 2200
const MAX_MS = 4 * 60 * 1000

function pickMime(): string | undefined {
  const options = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
  return options.find((m) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(m))
}

/** Records one answer from the microphone and hands back the audio blob. */
export function useRecorder(mode: MicMode, onAudio: (blob: Blob) => void) {
  const [state, setState] = useState<RecorderState>('idle')
  const [level, setLevel] = useState(0)
  const stream = useRef<MediaStream | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const ctx = useRef<AudioContext | null>(null)
  const raf = useRef<number | null>(null)
  const onAudioRef = useRef(onAudio)
  useEffect(() => {
    onAudioRef.current = onAudio
  }, [onAudio])

  const cleanup = useCallback(() => {
    if (raf.current) cancelAnimationFrame(raf.current)
    raf.current = null
    stream.current?.getTracks().forEach((t) => t.stop())
    stream.current = null
    void ctx.current?.close().catch(() => {})
    ctx.current = null
    setLevel(0)
  }, [])

  const stop = useCallback(() => {
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
  }, [])

  const start = useCallback(async () => {
    if (recorder.current?.state === 'recording') return
    setState('requesting')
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
      const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' })
      if (blob.size > 0) onAudioRef.current(blob)
    }
    recorder.current = rec
    rec.start(250)
    setState(mode === 'auto' ? 'listening' : 'recording')

    // Level meter + silence detection.
    const ac = new AudioContext()
    ctx.current = ac
    const analyser = ac.createAnalyser()
    analyser.fftSize = 1024
    ac.createMediaStreamSource(stream.current).connect(analyser)
    const buf = new Float32Array(analyser.fftSize)
    const startedAt = performance.now()
    let heardSpeech = false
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
        silentSince = null
        setState('recording')
      } else if (heardSpeech && mode === 'auto') {
        silentSince ??= now
        if (now - silentSince > SILENCE_MS) return stop()
      }
      if (now - startedAt > MAX_MS) return stop()
      raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
  }, [mode, cleanup, stop])

  const cancel = useCallback(() => {
    const rec = recorder.current
    if (rec && rec.state !== 'inactive') {
      rec.onstop = () => {
        cleanup()
        setState('idle')
      }
      rec.stop()
    }
  }, [cleanup])

  useEffect(() => cancel, [cancel])

  return { state, level, start, stop, cancel }
}
