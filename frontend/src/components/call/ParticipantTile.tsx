import { useEffect, useRef } from 'react'
import { initials, nameHue } from './initials'

/** One person in the call: webcam video when on, otherwise an initials badge. */
export function ParticipantTile({
  name,
  role,
  speaking = false,
  level = 0,
  status,
  video = null,
  mirror = false,
  size = 'large',
}: {
  name: string
  role?: string
  /** Shows the speaking ring (also announced in the name chip, not colour alone). */
  speaking?: boolean
  /** 0..1 microphone level, scales the ring while recording. */
  level?: number
  status?: string
  video?: MediaStream | null
  mirror?: boolean
  size?: 'large' | 'small' | 'pip'
}) {
  const videoEl = useRef<HTMLVideoElement | null>(null)
  useEffect(() => {
    if (videoEl.current) videoEl.current.srcObject = video
  }, [video])

  const hue = nameHue(name)
  return (
    <figure
      className={`tile tile-${size} ${speaking ? 'speaking' : ''}`}
      style={{ '--ring': `${Math.round(level * 6)}px` } as React.CSSProperties}
      aria-label={`${name}${role ? `, ${role}` : ''}${speaking ? ', speaking' : ''}`}
    >
      {video ? (
        <video ref={videoEl} className={mirror ? 'mirror' : undefined} autoPlay muted playsInline />
      ) : (
        <div
          className="badge"
          aria-hidden
          style={{ background: `hsl(${hue} 45% 42%)` } as React.CSSProperties}
        >
          {initials(name)}
        </div>
      )}
      <figcaption className="tile-name">
        {speaking && <span className="speaking-dot" aria-hidden />}
        {name}
        {role && <span className="tile-role"> · {role}</span>}
        {status && <span className="tile-status"> · {status}</span>}
      </figcaption>
    </figure>
  )
}
