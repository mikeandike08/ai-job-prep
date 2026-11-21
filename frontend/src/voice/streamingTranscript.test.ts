import { describe, expect, it } from 'vitest'
import { StreamingTranscript } from './streamingTranscript'

const blob = (s: string) => new Blob([s])
const tick = () => new Promise((r) => setTimeout(r, 0))

describe('StreamingTranscript', () => {
  it('transcribes pieces in order as they arrive, with the text so far as context', async () => {
    const seen: [string, string][] = []
    const updates: string[] = []
    const t = new StreamingTranscript(
      async (audio, previous) => {
        const word = await audio.text()
        seen.push([word, previous])
        return word
      },
      (text) => updates.push(text),
    )
    t.add(blob('I led'), 0, false)
    t.add(blob('the migration'), 1, false)
    await tick()
    expect(updates.at(-1)).toBe('I led the migration') // ready before the speaker stops
    t.add(blob('to Postgres.'), 2, true)
    expect(await t.finished()).toBe('I led the migration to Postgres.')
    expect(seen.map((s) => s[1])).toEqual(['', 'I led', 'I led the migration'])
  })

  it('skips silent pieces and keeps going after one fails', async () => {
    const t = new StreamingTranscript(async (audio) => {
      const word = await audio.text()
      if (word === 'bad') throw new Error('decode failed')
      return word
    })
    t.add(blob('hello'), 0, false)
    t.add(blob('bad'), 1, false)
    t.add(new Blob([]), 2, true)
    expect(await t.finished()).toBe('hello')
  })

  it('fails only when nothing at all was understood', async () => {
    const t = new StreamingTranscript(async () => {
      throw new Error('voice service down')
    })
    t.add(blob('x'), 0, true)
    await expect(t.finished()).rejects.toThrow('voice service down')
  })

  it('skips a piece that hangs, so the answer still finishes', async () => {
    const t = new StreamingTranscript(
      async (audio) => {
        const word = await audio.text()
        return word === 'stuck' ? new Promise<string>(() => {}) : word
      },
      () => {},
      20,
    )
    t.add(blob('I led'), 0, false)
    t.add(blob('stuck'), 1, false)
    t.add(blob('the migration.'), 2, true)
    expect(await t.finished()).toBe('I led the migration.')
    expect(t.failed).toBe(true)
  })
})
