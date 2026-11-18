import { Suspense, lazy } from 'react'
import type { CodeLanguage, CodingProblem } from '../api/client'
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
}) {
  return (
    <aside className="problem-panel" aria-label="Coding problem">
      {problem ? (
        <details className="card problem" open>
          <summary>
            <strong>{problem.title}</strong>{' '}
            {problem.source && (
              <span className="pill small">
                {problem.source === 'bank' ? 'Classic problem' : 'Tailored to this job'}
              </span>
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
    </aside>
  )
}
