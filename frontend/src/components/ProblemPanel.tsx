import { Suspense, lazy } from 'react'
import type { CodeLanguage, CodingProblem } from '../api/client'
import type { RunOutcome } from '../runner/runner'
import { LANGUAGES } from './codeLanguages'

const CodeEditor = lazy(() => import('./CodeEditor'))

/** Render `backtick` spans as inline code (statements use them for names and values). */
function withInlineCode(text: string) {
  return text.split(/(`[^`]+`)/g).map((part, i) =>
    part.startsWith('`') && part.endsWith('`') && part.length > 2 ? (
      <code key={i}>{part.slice(1, -1)}</code>
    ) : (
      part
    ),
  )
}

/** Problem statement + shared editor shown during coding interviews. */
export function ProblemPanel({
  problem,
  language,
  code,
  onLanguage,
  onCode,
  onSendUpdate,
  canSend,
  dirty,
  disabled,
  canRun,
  running,
  runStatus,
  run,
  onRun,
}: {
  problem: CodingProblem | null
  language: CodeLanguage
  code: string
  onLanguage: (l: CodeLanguage) => void
  onCode: (c: string) => void
  onSendUpdate: () => void
  canSend: boolean
  dirty: boolean
  disabled: boolean
  canRun: boolean
  running: boolean
  runStatus: string | null
  run: RunOutcome | null
  onRun: () => void
}) {
  return (
    <aside className="problem-panel" aria-label="Coding problem">
      {problem ? (
        <details className="card problem" open>
          <summary>
            <strong>{problem.title}</strong>{' '}
            {problem.leetcode ? (
              <a className="pill small" href={problem.leetcode.url} target="_blank" rel="noreferrer">
                LeetCode {problem.leetcode.number}
                {problem.leetcode.variant ? ' (variant)' : ''}
              </a>
            ) : (
              problem.source && (
                <span className="pill small">
                  {problem.source === 'bank' ? 'Classic problem' : 'Tailored to this job'}
                </span>
              )
            )}
          </summary>
          <div className="stack-sm">
            {problem.statement.split(/\n{2,}/).map((p, i) => (
              <p key={i}>{withInlineCode(p)}</p>
            ))}
            {problem.examples.map((ex, i) => (
              <div key={i} className="example">
                <div>
                  <span className="muted small">Input</span> <code>{ex.input}</code>
                </div>
                <div>
                  <span className="muted small">Output</span> <code>{ex.output}</code>
                </div>
                {ex.explanation && <div className="muted small">{ex.explanation}</div>}
              </div>
            ))}
            {problem.constraints.length > 0 && (
              <ul className="small">
                {problem.constraints.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            )}
          </div>
        </details>
      ) : (
        <p className="card muted small">The interviewer will introduce the coding problem.</p>
      )}

      <div className="editor-bar row center">
        <label htmlFor="code-lang" className="small">
          Language
        </label>
        <select
          id="code-lang"
          value={language}
          onChange={(e) => onLanguage(e.target.value as CodeLanguage)}
        >
          {LANGUAGES.map((l) => (
            <option key={l.id} value={l.id}>
              {l.label}
            </option>
          ))}
        </select>
        <span className="muted small">{dirty ? 'Unsent changes' : 'Interviewer is up to date'}</span>
        {canRun && (
          <button type="button" className="secondary" onClick={onRun} disabled={running}>
            {running ? 'Running…' : 'Run tests'}
          </button>
        )}
        <button
          type="button"
          className="secondary"
          onClick={onSendUpdate}
          disabled={!canSend || !dirty}
        >
          Send code update
        </button>
      </div>
      <div className="editor-box">
        <Suspense fallback={<p className="muted small">Loading editor…</p>}>
          <CodeEditor value={code} language={language} onChange={onCode} readOnly={disabled} />
        </Suspense>
      </div>
      {!canRun && problem && (
        <p className="muted small">
          Running tests works for Python, JavaScript and TypeScript. For {language}, the
          interviewer reviews your code instead.
        </p>
      )}
      {(running || run) && <RunResults run={run} running={running} status={runStatus} />}
    </aside>
  )
}

function RunResults({
  run,
  running,
  status,
}: {
  run: RunOutcome | null
  running: boolean
  status: string | null
}) {
  if (running || !run) return <p className="muted small" role="status">{status ?? 'Running…'}</p>
  if (run.fatal)
    return (
      <div className="card run-results" role="status">
        <p className="error-text">
          <strong>{run.timedOut ? 'Timed out' : "Couldn't run"}</strong>
        </p>
        <pre className="code-view">{run.fatal}</pre>
      </div>
    )
  const visible = run.tests.filter((t) => t.visible)
  const hidden = run.tests.filter((t) => !t.visible)
  const firstHiddenFail = hidden.find((t) => !t.passed)
  const ok = run.passed === run.total
  return (
    <div className="card run-results stack-sm" role="status">
      <p>
        <span className={`pill ${ok ? 'ok' : 'warn'}`}>
          {run.passed}/{run.total} passed
        </span>{' '}
        <span className="muted small">
          {visible.filter((t) => t.passed).length}/{visible.length} examples ·{' '}
          {hidden.filter((t) => t.passed).length}/{hidden.length} hidden
        </span>
      </p>
      {[...visible, ...(firstHiddenFail ? [firstHiddenFail] : [])].map((t, i) => (
        <div key={i} className={`test-row ${t.passed ? 'pass' : 'fail'}`}>
          <div className="small">
            {t.passed ? '✓' : '✗'} {t.visible ? 'Example' : 'Hidden test'} · <code>{t.input}</code>
          </div>
          {!t.passed && (
            <div className="small">
              {t.error ? (
                <span className="error-text">{t.error}</span>
              ) : (
                <>
                  expected <code>{t.expected}</code>, got <code>{t.gotText}</code>
                </>
              )}
            </div>
          )}
          {t.stdout && <pre className="code-view small">{t.stdout}</pre>}
        </div>
      ))}
    </div>
  )
}
