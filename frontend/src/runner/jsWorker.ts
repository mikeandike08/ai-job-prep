/// <reference lib="webworker" />
// JavaScript/TypeScript sandbox in a dedicated worker. TypeScript is stripped with sucrase
// (no type checking, like most interview pads). Network and code-loading APIs are removed
// before any solution code runs.
import { transform } from 'sucrase'
import { type RunRequest, type TestOutcome, type WorkerReply, camel, lockDownWorker } from './protocol'

lockDownWorker(self as unknown as Record<string, unknown>)

function errorText(e: unknown): string {
  if (e instanceof Error) {
    const line = /<anonymous>:(\d+)/.exec(e.stack ?? '')?.[1]
    // new Function adds two header lines before the body.
    return `${e.name}: ${e.message}${line ? ` (line ${Number(line) - 2})` : ''}`
  }
  return String(e)
}

self.onmessage = (ev: MessageEvent<RunRequest>) => {
  const req = ev.data
  const post = (m: WorkerReply) => self.postMessage(m)
  const fnName = camel(req.fn)
  let source = req.code
  try {
    if (req.language === 'typescript')
      source = transform(source, { transforms: ['typescript'], disableESTransforms: true }).code
  } catch (e) {
    post({ id: req.id, type: 'fatal', error: `TypeScript: ${errorText(e)}` })
    return
  }
  let logs: string[] = []
  const fakeConsole = {
    log: (...a: unknown[]) => logs.push(a.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(' ')),
  }
  let fn: unknown
  try {
    // eslint-disable-next-line @typescript-eslint/no-implied-eval
    const factory = new Function(
      'console',
      `${source}\n;return typeof ${fnName} === 'function' ? ${fnName} : undefined;`,
    )
    fn = factory({ ...fakeConsole, error: fakeConsole.log, warn: fakeConsole.log, info: fakeConsole.log })
  } catch (e) {
    post({ id: req.id, type: 'fatal', error: errorText(e) })
    return
  }
  if (typeof fn !== 'function') {
    post({ id: req.id, type: 'fatal', error: `Define a function named ${fnName}.` })
    return
  }
  const results: TestOutcome[] = []
  for (const t of req.tests) {
    logs = []
    const start = performance.now()
    let res: TestOutcome
    try {
      const got = (fn as (...a: unknown[]) => unknown)(...structuredClone(t.args))
      JSON.stringify(got)
      res = { ok: true, got: got === undefined ? null : got, ms: 0 }
    } catch (e) {
      res = { ok: false, error: errorText(e), ms: 0 }
    }
    res.ms = Math.round((performance.now() - start) * 100) / 100
    res.stdout = logs.join('\n').slice(-2000)
    results.push(res)
  }
  post({ id: req.id, type: 'done', results })
}
