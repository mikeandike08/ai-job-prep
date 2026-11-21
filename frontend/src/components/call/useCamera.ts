import { useCallback, useEffect, useRef, useState } from 'react'

const PREF = 'jobprep.camera'

/** Optional webcam self-view. The stream stays on this device (kept in one place so a
 * future "record yourself" feature can reuse it). Off by default; remembers the choice. */
export function useCamera() {
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [error, setError] = useState<string | null>(null)
  const current = useRef<MediaStream | null>(null)

  const stop = useCallback(() => {
    current.current?.getTracks().forEach((t) => t.stop())
    current.current = null
    setStream(null)
  }, [])

  const start = useCallback(async () => {
    try {
      const s = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
        audio: false,
      })
      current.current = s
      setStream(s)
      setError(null)
      return true
    } catch {
      setError('Camera access was blocked. Allow it in your browser to see yourself.')
      return false
    }
  }, [])

  const toggle = useCallback(async () => {
    const turningOn = !current.current
    if (turningOn) {
      const ok = await start()
      try {
        localStorage.setItem(PREF, ok ? 'on' : 'off')
      } catch {
        // preference only
      }
    } else {
      stop()
      try {
        localStorage.setItem(PREF, 'off')
      } catch {
        // preference only
      }
    }
  }, [start, stop])

  // Restore the last choice (only ever asks for the camera if the user turned it on before).
  useEffect(() => {
    let wanted = false
    try {
      wanted = localStorage.getItem(PREF) === 'on'
    } catch {
      wanted = false
    }
    let alive = true
    if (wanted && typeof navigator.mediaDevices !== 'undefined') {
      navigator.mediaDevices
        .getUserMedia({ video: { width: { ideal: 640 }, facingMode: 'user' }, audio: false })
        .then(
          (s) => {
            if (!alive) return s.getTracks().forEach((t) => t.stop())
            current.current = s
            setStream(s)
          },
          () => {},
        )
    }
    return () => {
      alive = false
      current.current?.getTracks().forEach((t) => t.stop())
      current.current = null
    }
  }, [])

  return { stream, on: !!stream, error, toggle, stop }
}
