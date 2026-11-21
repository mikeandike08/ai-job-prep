import type { ReactNode } from 'react'

/** A labelled control-bar button: icon above a short text label (the label is the name). */
export function CallButton({
  icon,
  label,
  onClick,
  pressed,
  disabled,
  variant,
  controls,
}: {
  icon: ReactNode
  label: string
  onClick: () => void
  pressed?: boolean
  disabled?: boolean
  variant?: 'primary' | 'danger'
  controls?: string
}) {
  return (
    <button
      type="button"
      className={`call-btn ${variant ?? ''} ${pressed === false ? 'off' : ''}`}
      onClick={onClick}
      aria-pressed={pressed}
      aria-controls={controls}
      disabled={disabled}
    >
      {icon}
      <span>{label}</span>
    </button>
  )
}
