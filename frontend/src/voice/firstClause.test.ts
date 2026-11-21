import { describe, expect, it } from 'vitest'
import { splitFirstSentence } from './firstClause'

describe('splitFirstSentence', () => {
  it('splits a long sentence at its first comma', () => {
    const s =
      'That makes sense, and cutting p95 latency by forty percent with only a cache layer is a lot.'
    expect(splitFirstSentence(s)).toEqual([
      'That makes sense,',
      'and cutting p95 latency by forty percent with only a cache layer is a lot.',
    ])
  })

  it('keeps short sentences, and long ones without a usable comma, whole', () => {
    expect(splitFirstSentence('Tell me about yourself.')).toEqual(['Tell me about yourself.'])
    const noComma =
      'Walk me through how you would design the rate limiter for a public API used by many clients.'
    expect(splitFirstSentence(noComma)).toEqual([noComma])
    const commaAtEnd =
      'Walk me through how you would design the rate limiter for a public API used by many, ok.'
    expect(splitFirstSentence(commaAtEnd)).toEqual([commaAtEnd])
  })
})
