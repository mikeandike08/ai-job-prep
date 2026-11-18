import { Suspense, lazy } from 'react'
import type { BoardElement, DesignProblem } from '../api/client'

const Whiteboard = lazy(() => import('../whiteboard/Whiteboard'))

/** Design prompt + shared whiteboard shown during system design interviews. */
export function DesignPanel({
  problem,
  initialBoard,
  onBoard,
  onSendUpdate,
  canSend,
  dirty,
  disabled,
}: {
  problem: DesignProblem | null
  initialBoard: BoardElement[] | null
  onBoard: (elements: BoardElement[]) => void
  onSendUpdate: () => void
  canSend: boolean
  dirty: boolean
  disabled: boolean
}) {
  return (
    <aside className="problem-panel design-panel" aria-label="System design prompt">
      {problem ? (
        <div className="card problem stack-sm">
          <div className="row center">
            <strong>{problem.title}</strong>
            <span className="pill small">
              {problem.source === 'bank' ? 'Classic prompt' : 'Tailored to this job'}
            </span>
          </div>
          <p>{problem.prompt}</p>
          <p className="muted small">
            Ask about requirements and scale before you design. Draw boxes and arrows below and
            label them: the interviewer reads the labels and connections, not the layout.
          </p>
        </div>
      ) : (
        <p className="card muted small">The interviewer will introduce the design prompt.</p>
      )}
      <div className="editor-bar row center">
        <span className="muted small">
          {dirty ? 'Unsent changes' : 'Interviewer is up to date'}
        </span>
        <button
          type="button"
          className="secondary"
          onClick={onSendUpdate}
          disabled={!canSend || !dirty}
        >
          Send whiteboard update
        </button>
      </div>
      <div className="whiteboard-box" data-testid="whiteboard">
        <Suspense fallback={<p className="muted small">Loading whiteboard…</p>}>
          <Whiteboard initial={initialBoard} onChange={onBoard} readOnly={disabled} />
        </Suspense>
      </div>
      <p className="muted small">Your board is also sent with each answer whenever it changed.</p>
    </aside>
  )
}
