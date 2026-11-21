/**
 * Transcribes an answer piece by piece while it's being spoken (vault: Next Round Plan § A2).
 * Pieces are transcribed one at a time, in order; each gets the end of the text so far as
 * context, so words cut at a boundary are still recognised. `finished()` resolves once the
 * last piece is done: by then only that last piece was left to wait for.
 */
export type TranscribePiece = (audio: Blob, previous: string) => Promise<string>

/** A piece that takes longer than this is skipped, so "Transcribing…" can never hang. */
export const PIECE_TIMEOUT_MS = 30_000

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('Transcription took too long.')), ms)
  })
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer))
}

export class StreamingTranscript {
  private parts: string[] = []
  private chain: Promise<void> = Promise.resolve()
  private lastIndex: number | null = null
  private error: Error | null = null
  private settle: (() => void) | null = null
  private done: Promise<void>

  private readonly transcribe: TranscribePiece
  private readonly onUpdate: (text: string) => void
  private readonly timeoutMs: number

  constructor(
    transcribe: TranscribePiece,
    onUpdate: (text: string) => void = () => {},
    timeoutMs = PIECE_TIMEOUT_MS,
  ) {
    this.transcribe = transcribe
    this.onUpdate = onUpdate
    this.timeoutMs = timeoutMs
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
          audio.size > 0
            ? (await withTimeout(this.transcribe(audio, this.text.slice(-200)), this.timeoutMs)).trim()
            : ''
      } catch (e) {
        this.error = e as Error
        this.parts[index] = ''
      }
      this.onUpdate(this.text)
      if (this.lastIndex !== null && this.parts.length > this.lastIndex) this.settle?.()
    })
  }

  /** True when some piece couldn't be transcribed: the text may have a gap. */
  get failed(): boolean {
    return this.error !== null
  }

  /** The whole answer's text. Rejects only if nothing could be transcribed at all. */
  async finished(): Promise<string> {
    await this.done
    if (!this.text && this.error) throw this.error
    return this.text
  }
}
