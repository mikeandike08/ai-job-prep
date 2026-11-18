/// <reference lib="webworker" />
// Python sandbox: Pyodide (CPython in WebAssembly) in a dedicated worker.
// The runtime comes from our backend (/api/runtime/pyodide/, cached locally after first use).
// After it loads, network and code-loading APIs are removed, so solutions can only compute.
import { type RunRequest, type TestOutcome, type WorkerReply, lockDownWorker } from './protocol'

type Pyodide = {
  runPython: (code: string) => unknown
  globals: { set: (k: string, v: unknown) => void }
}

const HARNESS = `
import json, sys, io, copy, time, traceback

def __jobprep_run(code, fn_name, tests_json):
    ns = {"__name__": "__solution__"}
    try:
        exec(compile(code, "<solution>", "exec"), ns)
    except BaseException as e:
        lines = traceback.format_exception_only(type(e), e)
        return json.dumps({"fatal": "".join(lines).strip()})
    fn = ns.get(fn_name)
    if not callable(fn):
        return json.dumps({"fatal": f"Define a function named {fn_name}."})
    out = []
    for test in json.loads(tests_json):
        buf, old = io.StringIO(), sys.stdout
        sys.stdout = buf
        start = time.perf_counter()
        try:
            got = fn(*copy.deepcopy(test["args"]))
            json.dumps(got)
            res = {"ok": True, "got": got}
        except BaseException as e:
            tb = traceback.extract_tb(e.__traceback__)
            line = next((f.lineno for f in reversed(tb) if f.filename == "<solution>"), None)
            where = f" (line {line})" if line else ""
            res = {"ok": False, "error": f"{type(e).__name__}: {e}{where}"}
        finally:
            sys.stdout = old
        res["ms"] = round((time.perf_counter() - start) * 1000, 2)
        res["stdout"] = buf.getvalue()[-2000:]
        out.append(res)
    return json.dumps({"results": out})
`

let pyodide: Pyodide | null = null

async function load(id: number): Promise<Pyodide> {
  if (pyodide) return pyodide
  const post = (m: WorkerReply) => self.postMessage(m)
  post({ id, type: 'status', message: 'Loading Python (first time downloads about 12 MB)…' })
  const base = new URL('/api/runtime/pyodide/', self.location.origin).href
  const mod = await import(/* @vite-ignore */ base + 'pyodide.mjs')
  const py: Pyodide = await mod.loadPyodide({ indexURL: base, stdout: () => {}, stderr: () => {} })
  py.runPython(HARNESS)
  lockDownWorker(self as unknown as Record<string, unknown>)
  py.runPython('import sys\nfor m in ("js", "pyodide.ffi", "pyodide.http"): sys.modules[m] = None')
  pyodide = py
  return py
}

self.onmessage = async (ev: MessageEvent<RunRequest>) => {
  const req = ev.data
  const post = (m: WorkerReply) => self.postMessage(m)
  try {
    const py = await load(req.id)
    post({ id: req.id, type: 'status', message: 'Running tests…' })
    py.globals.set('__code', req.code)
    py.globals.set('__fn', req.fn)
    py.globals.set('__tests', JSON.stringify(req.tests))
    const raw = py.runPython('__jobprep_run(__code, __fn, __tests)') as string
    const out = JSON.parse(raw) as { results?: TestOutcome[]; fatal?: string }
    if (out.fatal) post({ id: req.id, type: 'fatal', error: out.fatal })
    else post({ id: req.id, type: 'done', results: out.results ?? [] })
  } catch (e) {
    post({ id: req.id, type: 'fatal', error: String((e as Error).message ?? e) })
  }
}
