import { useCallback, useEffect, useRef, useState } from 'react'
import { speak } from '../api/client'

/**
 * Speaks sentences in order as they arrive. The next sentence is fetched while the current
 * one plays, so speech starts after the first sentence and has no gaps between sentences.
 */
export type Synth = (text: string, signal: AbortSignal) => Promise<Blob>

export function useSpeechQueue(
  enabled: boolean,
  onError?: (message: string) => void,
  synth: Synth = speak,
) {
  const queue = useRef<Promise<Blob | null>[]>([])
  const playing = useRef(false)
  const audio = useRef<HTMLAudioElement | null>(null)
  const abort = useRef(new AbortController())
  const [speaking, setSpeaking] = useState(false)
  const onErrorRef = useRef(onError)
  const synthRef = useRef(synth)
  useEffect(() => {
    onErrorRef.current = onError
    synthRef.current = synth
  }, [onError, synth])

  const pump = useCallback(async () => {
    if (playing.current) return
    playing.current = true
    setSpeaking(true)
    while (queue.current.length) {
      const blob = await queue.current.shift()!
      if (!blob) continue
      const url = URL.createObjectURL(blob)
      try {
        const el = (audio.current ??= new Audio())
        el.src = url
        await new Promise<void>((resolve) => {
          el.onended = () => resolve()
          el.onerror = () => resolve()
          // play() returns a promise in modern browsers, undefined in some older ones.
          Promise.resolve(el.play()).catch(() => resolve())
        })
      } finally {
        URL.revokeObjectURL(url)
      }
    }
    playing.current = false
    setSpeaking(false)
  }, [])

  const enqueue = useCallback(
    (text: string) => {
      if (!enabled || !text.trim()) return
      const signal = abort.current.signal
      queue.current.push(
        synthRef.current(text, signal).catch((e: Error) => {
          if (e.name !== 'AbortError') onErrorRef.current?.(e.message)
          return null
        }),
      )
      void pump()
    },
    [enabled, pump],
  )

  const stop = useCallback(() => {
    abort.current.abort()
    abort.current = new AbortController()
    queue.current = []
    audio.current?.pause()
    if (audio.current) audio.current.currentTime = 0
    playing.current = false
    setSpeaking(false)
  }, [])

  useEffect(() => stop, [stop])

  return { enqueue, stop, speaking }
}
