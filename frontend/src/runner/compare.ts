// Same comparison rules as the backend (jobprep/coding/spec.py: outputs_equal).

export type CompareMode = 'exact' | 'unordered' | 'float'
const TOL = 1e-6

function canon(v: unknown): string {
  return JSON.stringify(v, (_k, x) =>
    x && typeof x === 'object' && !Array.isArray(x)
      ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => (a < b ? -1 : 1)))
      : x,
  )
}

export function outputsEqual(mode: CompareMode, expected: unknown, actual: unknown): boolean {
  if (mode === 'float') {
    if (Array.isArray(expected) && Array.isArray(actual))
      return (
        expected.length === actual.length && expected.every((e, i) => outputsEqual('float', e, actual[i]))
      )
    const e = Number(expected)
    const a = Number(actual)
    if (!Number.isFinite(e) || !Number.isFinite(a)) return false
    return Math.abs(e - a) <= Math.max(TOL, TOL * Math.abs(e))
  }
  if (mode === 'unordered') {
    if (!Array.isArray(expected) || !Array.isArray(actual)) return false
    const sort = (xs: unknown[]) => xs.map(canon).sort()
    return canon(sort(expected)) === canon(sort(actual))
  }
  return canon(expected) === canon(actual)
}
