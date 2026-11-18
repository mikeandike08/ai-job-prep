// Messages between the page and the sandbox workers (vault: Systems/Code Editor.md, PR 3).

export type RunLanguage = 'python' | 'javascript' | 'typescript'
export const RUNNABLE: readonly string[] = ['python', 'javascript', 'typescript']

export interface RunRequest {
  id: number
  language: RunLanguage
  code: string
  /** Function name as written in the problem (snake_case); JS/TS use the camelCase form. */
  fn: string
  tests: { args: unknown[] }[]
}

export interface TestOutcome {
  ok: boolean
  got?: unknown
  error?: string
  stdout?: string
  ms: number
}

export type WorkerReply =
  | { id: number; type: 'status'; message: string }
  | { id: number; type: 'done'; results: TestOutcome[] }
  | { id: number; type: 'fatal'; error: string }

/** Remove every way to talk to the network or spawn more code, so code in a worker can only
 * compute. Called after the runtime has loaded. */
export function lockDownWorker(scope: Record<string, unknown>) {
  const names = [
    'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'importScripts', 'Worker',
    'SharedWorker', 'BroadcastChannel', 'indexedDB', 'caches', 'WebTransport', 'Request',
  ] // prettier-ignore
  for (const name of names) {
    for (let obj: object | null = scope; obj; obj = Object.getPrototypeOf(obj)) {
      try {
        if (Object.prototype.hasOwnProperty.call(obj, name))
          Object.defineProperty(obj, name, { value: undefined, writable: false, configurable: false })
      } catch {
        // non-configurable in this browser; the copy on self is still replaced below
      }
    }
    try {
      Object.defineProperty(scope, name, { value: undefined, writable: false, configurable: false })
    } catch {
      // already locked
    }
  }
}

export function camel(name: string): string {
  const [head, ...rest] = name.split('_')
  return head + rest.map((w) => w.slice(0, 1).toUpperCase() + w.slice(1)).join('')
}
