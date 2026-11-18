// Horizontal bars of average score (1-5) per rubric dimension. Magnitude in one hue;
// values printed in text ink beside each bar; <= 24px thick with a 4px rounded data-end.

export interface DimensionAverage {
  id: string
  name: string
  average: number
  count: number
}

export function DimensionBars({ items }: { items: DimensionAverage[] }) {
  return (
    <ul className="dim-bars" aria-label="Average score by rubric area (1 to 5)">
      {items.map((d) => (
        <li key={d.id} title={`${d.name}: ${d.average.toFixed(1)} / 5 over ${d.count} interview(s)`}>
          <span className="dim-name">{d.name}</span>
          <span className="dim-track">
            <span className="dim-fill" style={{ width: `${(d.average / 5) * 100}%` }} />
          </span>
          <span className="dim-value">{d.average.toFixed(1)}</span>
        </li>
      ))}
    </ul>
  )
}
