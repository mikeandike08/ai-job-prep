// The page's handle on the browser-voice worker: speak text, transcribe recordings.
// One worker per page, created on first use. Model loading takes a few seconds from cache
// (the first time it downloads ~190 MB, then the browser keeps it).
import { DOWNLOAD_MB, type FromWorker, MODEL_FILES, type ToWorker } from './protocol'

export { DOWNLOAD_MB }

type Pending = { resolve: (v: never) => void; reject: (e: Error) => void }

class BrowserVoice {
  private worker: Worker | null = null
  private nextId = 1
  private pending = new Map<number, Pending>()
  private loading: Promise<void> | null = null
  private progressListeners = new Set<(fraction: number) => void>()

  private get w(): Worker {
    if (!this.worker) {
      this.worker = new Worker(new URL('./voiceWorker.ts', import.meta.url), { type: 'module' })
      this.worker.onmessage = (ev: MessageEvent<FromWorker>) => this.receive(ev.data)
      this.worker.onerror = (ev) => {
        const err = new Error(ev.message || 'The voice engine stopped.')
        for (const p of this.pending.values()) p.reject(err)
        this.pending.clear()
      }
    }
    return this.worker
  }

  private loadDone: { resolve: () => void; reject: (e: Error) => void } | null = null

  private receive(msg: FromWorker) {
    if (msg.type === 'progress') {
      for (const l of this.progressListeners) l(msg.total ? msg.loaded / msg.total : 0)
    } else if (msg.type === 'loaded') {
      this.loadDone?.resolve()
    } else if (msg.type === 'error' && msg.id === undefined) {
      this.loadDone?.reject(new Error(msg.message))
    } else if ('id' in msg && msg.id !== undefined) {
      const p = this.pending.get(msg.id)
      if (!p) return
      this.pending.delete(msg.id)
      if (msg.type === 'error') p.reject(new Error(msg.message))
      else if (msg.type === 'audio') p.resolve(new Blob([msg.wav], { type: 'audio/wav' }) as never)
      else if (msg.type === 'text') p.resolve(msg.text as never)
    }
  }

  private send<T>(msg: ToWorker, transfer: Transferable[] = []): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      if ('id' in msg) this.pending.set(msg.id, { resolve: resolve as (v: never) => void, reject })
      this.w.postMessage(msg, transfer)
    })
  }

  /** Load both models (downloading them the first time). Safe to call repeatedly. */
  load(onProgress?: (fraction: number) => void): Promise<void> {
    if (onProgress) this.progressListeners.add(onProgress)
    this.loading ??= new Promise<void>((resolve, reject) => {
      this.loadDone = { resolve, reject }
      this.w.postMessage({ type: 'load' } satisfies ToWorker)
    }).catch((e: Error) => {
      this.loading = null // let the user retry
      throw e
    })
    return this.loading.finally(() => {
      if (onProgress) this.progressListeners.delete(onProgress)
    })
  }

  async speak(
    text: string,
    opts: { voice: string; speed: number },
    signal?: AbortSignal,
  ): Promise<Blob> {
    const id = this.nextId++
    const job = this.send<Blob>({ type: 'speak', id, text, ...opts })
    if (!signal) return job
    return new Promise<Blob>((resolve, reject) => {
      const abort = () => reject(new DOMException('Aborted', 'AbortError'))
      if (signal.aborted) return abort()
      signal.addEventListener('abort', abort, { once: true })
      job.then(resolve, reject).finally(() => signal.removeEventListener('abort', abort))
    })
  }

  /** Recording (any format the browser can decode) -> text. */
  async transcribe(recording: Blob): Promise<string> {
    const audio = await toMono16k(recording)
    const id = this.nextId++
    return this.send<string>({ type: 'transcribe', id, audio }, [audio.buffer])
  }
}

/** Whisper wants 16 kHz mono floats; the browser resamples while decoding. */
export async function toMono16k(recording: Blob): Promise<Float32Array> {
  const ctx = new AudioContext({ sampleRate: 16000 })
  try {
    const decoded = await ctx.decodeAudioData(await recording.arrayBuffer())
    if (decoded.numberOfChannels === 1) return decoded.getChannelData(0).slice()
    const out = new Float32Array(decoded.length)
    for (let c = 0; c < decoded.numberOfChannels; c++) {
      const ch = decoded.getChannelData(c)
      for (let i = 0; i < ch.length; i++) out[i] += ch[i] / decoded.numberOfChannels
    }
    return out
  } finally {
    void ctx.close()
  }
}

/** True when the models are already in this browser's cache (no download needed). */
export async function browserVoiceDownloaded(): Promise<boolean> {
  try {
    if (typeof caches === 'undefined') return false
    const cache = await caches.open('transformers-cache')
    const base = `${location.origin}/api/runtime/hf/`
    const hits = await Promise.all(MODEL_FILES.map((f) => cache.match(base + f)))
    return hits.every(Boolean)
  } catch {
    return false
  }
}

/** Browsers that can run it: WebAssembly, workers, Cache Storage and audio decoding. */
export function browserVoiceSupported(): boolean {
  return (
    typeof WebAssembly === 'object' &&
    typeof Worker !== 'undefined' &&
    typeof caches !== 'undefined' &&
    typeof AudioContext !== 'undefined'
  )
}

export const browserVoice = new BrowserVoice()
