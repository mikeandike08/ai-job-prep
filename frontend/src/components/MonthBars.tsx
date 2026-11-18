// Vertical bars of spend per month (magnitude, one hue). <= 24px wide, 4px rounded data-end,
// square at the baseline, value labels in text ink, hover title per bar.

export function MonthBars({ months }: { months: { month: string; cost_usd: number }[] }) {
  const max = Math.max(...months.map((m) => m.cost_usd), 0.01)
  return (
    <div className="month-bars" role="img" aria-label="Spend per month">
      {months.map((m) => (
        <div key={m.month} className="month-col" title={`${m.month}: $${m.cost_usd.toFixed(2)}`}>
          <span className="small">${m.cost_usd.toFixed(2)}</span>
          <span className="month-track">
            <span className="month-fill" style={{ height: `${(m.cost_usd / max) * 100}%` }} />
          </span>
          <span className="muted small">{m.month.slice(2).replace('-', '/')}</span>
        </div>
      ))}
    </div>
  )
}
