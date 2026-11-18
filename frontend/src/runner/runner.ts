// Page-side sandbox manager: one worker per runtime, a timeout per run (the worker is killed
// and recreated if a solution loops forever), and result scoring.
import { type CompareMode, outputsEqual } from './compare'
import type { RunLanguage, RunRequest, TestOutcome, WorkerReply } from './protocol'

export interface TestCaseIn {
  args: unknown[]
  expected: unknown
  visible?: boolean
}

export interface ScoredTest extends TestOutcome {
  passed: boolean
  input: string
  expected: string
  gotText: string
  visible: boolean
}

export interface RunOutcome {
  language: RunLanguage
  passed: number
  total: number
  fatal?: string
  timedOut?: boolean
  tests: ScoredTest[]
}

/** Summary the interviewer and grader get (first few failures only). */
export interface RunSummary {
  language: RunLanguage
  passed: number
  total: number
  failures: { input: string; expected: string; got: string; error: string }[]
}

const show = (v: unknown) => JSON.stringify(v)

export function formatArgs(params: string[], args: unknown[]): string {
  return args.map((a, i) => `${params[i] ?? `arg${i}`} = ${JSON.stringify(a)}`).join(', ')
}

export function summarize(r: RunOutcome): RunSummary {
  const failures = r.fatal
    ? [{ input: '(all tests)', expected: '', got: '', error: r.fatal }]
    : r.tests
        .filter((t) => !t.passed)
        .slice(0, 3)
        .map((t) => ({ input: t.input, expected: t.expected, got: t.gotText, error: t.error ?? '' }))
  return { language: r.language, passed: r.passed, total: r.total, failures }
}

function makeWorker(lang: RunLanguage): Worker {
  return lang === 'python'
    ? new Worker(new URL('./pythonWorker.ts', import.meta.url), { type: 'module' })
    : new Worker(new URL('./jsWorker.ts', import.meta.url), { type: 'module' })
}

export class SandboxRunner {
  private workers = new Map<string, Worker>()
  private nextId = 1

  async run(
    opts: {
      language: RunLanguage
      code: string
      fn: string
      params: string[]
      tests: TestCaseIn[]
      compare: CompareMode
      timeoutMs?: number
    },
    onStatus?: (message: string) => void,
  ): Promise<RunOutcome> {
    const key = opts.language === 'python' ? 'python' : 'js'
    let worker = this.workers.get(key)
    if (!worker) {
      worker = makeWorker(opts.language)
      this.workers.set(key, worker)
    }
    const id = this.nextId++
    const req: RunRequest = {
      id,
      language: opts.language,
      code: opts.code,
      fn: opts.fn,
      tests: opts.tests.map((t) => ({ args: t.args })),
    }
    const reply = await new Promise<WorkerReply | 'timeout'>((resolve) => {
      let timer = 0
      const arm = (ms: number) => {
        clearTimeout(timer)
        timer = window.setTimeout(() => resolve('timeout'), ms)
      }
      // Loading the Python runtime the first time can take a while; time the run itself.
      arm(opts.language === 'python' ? 180_000 : (opts.timeoutMs ?? 5_000))
      worker!.onmessage = (ev: MessageEvent<WorkerReply>) => {
        const m = ev.data
        if (m.id !== id) return
        if (m.type === 'status') {
          onStatus?.(m.message)
          if (m.message.startsWith('Running')) arm(opts.timeoutMs ?? 5_000)
          return
        }
        clearTimeout(timer)
        resolve(m)
      }
      worker!.onerror = (ev) => {
        clearTimeout(timer)
        resolve({ id, type: 'fatal', error: ev.message || 'The sandbox crashed.' })
      }
      worker!.postMessage(req)
    })

    const base = { language: opts.language, total: opts.tests.length }
    if (reply === 'timeout') {
      worker.terminate()
      this.workers.delete(key)
      return { ...base, passed: 0, timedOut: true, fatal: 'Timed out: is there an infinite loop?', tests: [] }
    }
    if (reply.type === 'fatal') return { ...base, passed: 0, fatal: reply.error, tests: [] }
    if (reply.type !== 'done') return { ...base, passed: 0, fatal: 'Unexpected sandbox reply.', tests: [] }

    const tests: ScoredTest[] = reply.results.map((res, i) => {
      const t = opts.tests[i]
      const passed = res.ok && outputsEqual(opts.compare, t.expected, res.got)
      return {
        ...res,
        passed,
        input: formatArgs(opts.params, t.args),
        expected: show(t.expected),
        gotText: res.ok ? show(res.got) : '',
        visible: !!t.visible,
      }
    })
    return { ...base, passed: tests.filter((t) => t.passed).length, tests }
  }

  dispose() {
    for (const w of this.workers.values()) w.terminate()
    this.workers.clear()
  }
}
