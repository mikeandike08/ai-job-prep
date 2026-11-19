/// <reference lib="webworker" />
// Runs Kokoro (speech) and Whisper (recognition) off the main thread, on ONNX Runtime Web.
// Everything is fetched from our own origin: the backend proxies and caches the pinned model
// files and the WebAssembly runtime (see backend api/runtime.py), so the CSP stays 'self'.
import { type AutomaticSpeechRecognitionPipeline, env, pipeline } from '@huggingface/transformers'
import { KokoroTTS } from 'kokoro-js'
import { type FromWorker, STT_MODEL, TTS_MODEL, type ToWorker } from './protocol'

type Voice = NonNullable<NonNullable<Parameters<KokoroTTS['generate']>[1]>['voice']>

const origin = self.location.origin
env.allowLocalModels = false
env.remoteHost = `${origin}/api/runtime/hf/`
env.backends.onnx.wasm!.wasmPaths = `${origin}/api/runtime/ort/`

const post = (msg: FromWorker, transfer: Transferable[] = []) =>
  (self as unknown as DedicatedWorkerGlobalScope).postMessage(msg, transfer)

// Download progress across every file, for one progress bar.
const files = new Map<string, { loaded: number; total: number }>()
function onProgress(p: { status: string; file?: string; loaded?: number; total?: number }) {
  if (p.status !== 'progress' || !p.file || !p.total) return
  files.set(p.file, { loaded: p.loaded ?? 0, total: p.total })
  let loaded = 0
  let total = 0
  for (const f of files.values()) {
    loaded += f.loaded
    total += f.total
  }
  post({ type: 'progress', loaded, total })
}

// pipeline()'s overloads are too complex for TypeScript; this is the one we use.
const asrPipeline = pipeline as unknown as (
  task: 'automatic-speech-recognition',
  model: string,
  options: object,
) => Promise<AutomaticSpeechRecognitionPipeline>

let tts: Promise<KokoroTTS> | null = null
let stt: Promise<AutomaticSpeechRecognitionPipeline> | null = null

function load() {
  tts ??= KokoroTTS.from_pretrained(TTS_MODEL, {
    dtype: 'q8',
    device: 'wasm',
    progress_callback: onProgress,
  })
  stt ??= asrPipeline('automatic-speech-recognition', STT_MODEL, {
    dtype: { encoder_model: 'q8', decoder_model_merged: 'q8' },
    device: 'wasm',
    progress_callback: onProgress,
  })
  return Promise.all([tts, stt])
}

// kokoro-js always reads voices from huggingface.co, looking in this cache first. Fill the
// cache from our proxy so it never goes to the Hub.
const voicesReady = new Map<string, Promise<void>>()
function ensureVoice(voice: string) {
  let p = voicesReady.get(voice)
  if (!p) {
    p = (async () => {
      const hubUrl = `https://huggingface.co/${TTS_MODEL}/resolve/main/voices/${voice}.bin`
      const cache = await caches.open('kokoro-voices')
      if (await cache.match(hubUrl)) return
      const res = await fetch(
        `${origin}/api/runtime/hf/${TTS_MODEL}/resolve/main/voices/${voice}.bin`,
      )
      if (!res.ok) throw new Error(`Couldn't load the voice "${voice}".`)
      await cache.put(hubUrl, res)
    })()
    p.catch(() => voicesReady.delete(voice))
    voicesReady.set(voice, p)
  }
  return p
}

// One job at a time, in order: sentences must play in sequence.
let chain: Promise<unknown> = Promise.resolve()

self.onmessage = (ev: MessageEvent<ToWorker>) => {
  const msg = ev.data
  chain = chain.then(async () => {
    try {
      if (msg.type === 'load') {
        await load()
        post({ type: 'loaded', device: 'wasm' })
      } else if (msg.type === 'speak') {
        const [model] = await load()
        await ensureVoice(msg.voice)
        const audio = await model.generate(msg.text, {
          voice: msg.voice as Voice,
          speed: msg.speed,
        })
        const wav = await audio.toBlob().arrayBuffer()
        post({ type: 'audio', id: msg.id, wav }, [wav])
      } else if (msg.type === 'transcribe') {
        const [, asr] = await load()
        const out = await asr(msg.audio, { chunk_length_s: 30, stride_length_s: 5 })
        const text = Array.isArray(out) ? out.map((o) => o.text).join(' ') : out.text
        post({ type: 'text', id: msg.id, text: text.trim() })
      }
    } catch (e) {
      post({ type: 'error', id: 'id' in msg ? msg.id : undefined, message: (e as Error).message })
    }
  })
}
