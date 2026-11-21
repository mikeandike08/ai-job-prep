/**
 * Transcribes an answer piece by piece while it's being spoken (vault: Next Round Plan § A2).
 * Pieces are transcribed one at a time, in order; each gets the end of the text so far as
 * context, so words cut at a boundary are still recognised. `finished()` resolves once the
 * last piece is done: by then only that last piece was left to wait for.
 */
export type TranscribePiece = (audio: Blob, previous: string) => Promise<string>

export class StreamingTranscript {
  private parts: string[] = []
  private chain: Promise<void> = Promise.resolve()
  private lastIndex: number | null = null
  private error: Error | null = null
  private settle: (() => void) | null = null
  private done: Promise<void>

  private readonly transcribe: TranscribePiece
  private readonly onUpdate: (text: string) => void

  constructor(transcribe: TranscribePiece, onUpdate: (text: string) => void = () => {}) {
    this.transcribe = transcribe
    this.onUpdate = onUpdate
    this.done = new Promise((resolve) => {
      this.settle = resolve
    })
  }

  get text(): string {
    return this.parts.filter(Boolean).join(' ').replace(/\s+/g, ' ').trim()
  }

  add(audio: Blob, index: number, last: boolean): void {
    if (last) this.lastIndex = index
    this.chain = this.chain.then(async () => {
      try {
        // A piece can be silence only (e.g. the pause before "I'm done"): nothing to send.
        this.parts[index] =
          audio.size > 0 ? (await this.transcribe(audio, this.text.slice(-200))).trim() : ''
      } catch (e) {
        this.error = e as Error
        this.parts[index] = ''
      }
      this.onUpdate(this.text)
      if (this.lastIndex !== null && this.parts.length > this.lastIndex) this.settle?.()
    })
  }

  /** The whole answer's text. Rejects only if nothing could be transcribed at all. */
  async finished(): Promise<string> {
    await this.done
    if (!this.text && this.error) throw this.error
    return this.text
  }
}
