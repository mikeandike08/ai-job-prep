import { useState } from 'react'
import { type ProgressPoint, typeLabel } from '../api/client'

// Single-series line of overall score (0-100) per graded interview, oldest first.
// Marks per the dataviz spec: 2px line, 8px dots with a 2px surface ring, hairline grid,
// hollow dots = partial interviews (secondary encoding), hover tooltip, table fallback.

const W = 640
const H = 240
const PAD = { top: 16, right: 16, bottom: 28, left: 36 }
const TICKS = [0, 25, 50, 75, 100]

function label(p: ProgressPoint) {
  return [p.role_title, p.company].filter(Boolean).join(' at ') || 'Interview'
}

export function ScoreChart({ points }: { points: ProgressPoint[] }) {
  const [hover, setHover] = useState<number | null>(null)
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom
  const x = (i: number) =>
    PAD.left + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW)
  const y = (v: number) => PAD.top + innerH - (v / 100) * innerH
  const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p.overall_score)}`).join(' ')
  const slot = points.length > 1 ? innerW / (points.length - 1) : innerW
  const hp = hover !== null ? points[hover] : null

  return (
    <div className="chart" onMouseLeave={() => setHover(null)}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Overall score across ${points.length} graded interviews`}
      >
        {TICKS.map((t) => (
          <g key={t}>
            <line className="grid" x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} />
            <text className="axis" x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">
              {t}
            </text>
          </g>
        ))}
        {hp && (
          <line className="crosshair" x1={x(hover!)} x2={x(hover!)} y1={PAD.top} y2={PAD.top + innerH} />
        )}
        {points.length > 1 && <path className="series-line" d={path} />}
        {points.map((p, i) => (
          <circle
            key={p.interview_id}
            className={`series-dot ${p.partial ? 'hollow' : ''}`}
            cx={x(i)}
            cy={y(p.overall_score)}
            r={hover === i ? 6 : 4.5}
          />
        ))}
        {points.length > 0 && (
          <>
            <text className="axis" x={x(0)} y={H - 8} textAnchor={points.length === 1 ? 'middle' : 'start'}>
              {new Date(points[0].date).toLocaleDateString()}
            </text>
            {points.length > 1 && (
              <text className="axis" x={x(points.length - 1)} y={H - 8} textAnchor="end">
                {new Date(points.at(-1)!.date).toLocaleDateString()}
              </text>
            )}
          </>
        )}
        {points.map((p, i) => (
          <rect
            key={`hit-${p.interview_id}`}
            data-testid="hit"
            x={x(i) - slot / 2}
            y={PAD.top}
            width={slot}
            height={innerH}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
          />
        ))}
      </svg>
      {hp && (
        <div
          className={`tooltip ${x(hover!) > W * 0.65 ? 'from-right' : x(hover!) < W * 0.35 ? 'from-left' : ''}`}
          role="status"
          style={{ left: `${(x(hover!) / W) * 100}%`, top: `${(y(hp.overall_score) / H) * 100}%` }}
        >
          <strong>{Math.round(hp.overall_score)}</strong> / 100{hp.partial && ' (partial)'}
          <br />
          <span className="muted small">
            {label(hp)} · {typeLabel(hp.type)} · {hp.difficulty}
            <br />
            {new Date(hp.date).toLocaleDateString()}
          </span>
        </div>
      )}
    </div>
  )
}
