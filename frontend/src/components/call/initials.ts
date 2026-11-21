/** "Ada Lovelace" -> "AL", "sam" -> "S", "" -> fallback. */
export function initials(name: string | null | undefined, fallback = '?'): string {
  const words = (name ?? '').trim().split(/\s+/).filter(Boolean)
  if (!words.length) return fallback
  const first = words[0][0]
  const last = words.length > 1 ? words[words.length - 1][0] : ''
  return (first + last).toUpperCase()
}

/** A stable hue per name, so each interviewer keeps their colour. */
export function nameHue(name: string | null | undefined): number {
  let h = 0
  for (const ch of name ?? '') h = (h * 31 + ch.charCodeAt(0)) % 360
  return h
}
