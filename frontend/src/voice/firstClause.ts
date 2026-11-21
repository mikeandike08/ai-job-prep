/**
 * Speak a long first sentence in two parts so audio starts sooner: the text-to-speech time
 * grows with sentence length, and the rest is generated while the first part plays.
 */
export const LONG_SENTENCE = 90
const MIN_CLAUSE = 12 // "That makes sense," is fine; "Okay," alone is too choppy

export function splitFirstSentence(sentence: string): string[] {
  const text = sentence.trim()
  if (text.length <= LONG_SENTENCE) return [text]
  const at = text.indexOf(', ', MIN_CLAUSE)
  if (at < 0 || at > text.length - MIN_CLAUSE) return [text]
  return [text.slice(0, at + 1), text.slice(at + 2)]
}
