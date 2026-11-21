import type { ReactNode, RefObject } from 'react'
import type { Turn } from '../../api/client'
import { describeShort } from '../../whiteboard/board'

/** The call's chat panel: the conversation so far, and where typed answers go. */
export function MeetingChat({
  turns,
  interviewerName,
  streaming,
  showInterviewerText,
  notes,
  bottom,
  children,
}: {
  turns: Turn[]
  interviewerName: string
  streaming: string
  /** False when voice is on with captions off: interviewer lines show as "(spoken)". */
  showInterviewerText: boolean
  notes: ReactNode
  bottom: RefObject<HTMLDivElement | null>
  children?: ReactNode
}) {
  return (
    <aside className="meeting-chat" id="meeting-chat" aria-label="Meeting chat">
      <h2 className="chat-title">Meeting chat</h2>
      <div className="transcript" aria-live="polite">
        {turns.map((t) => {
          const who = t.speaker === 'interviewer' ? interviewerName : 'You'
          if (t.speaker === 'interviewer' && !showInterviewerText) {
            return (
              <div key={`${t.seq}-${t.speaker}`} className="bubble interviewer muted">
                <span className="who">{who}</span>
                <p>🔊 (spoken)</p>
              </div>
            )
          }
          return (
            <div key={`${t.seq}-${t.speaker}`} className={`bubble ${t.speaker}`}>
              <span className="who">{who}</span>
              {t.text && <p>{t.text}</p>}
              {t.code_snapshot != null && (
                <p className="muted small">
                  Shared code ({t.code_snapshot.split('\n').length} lines, {t.code_language})
                </p>
              )}
              {t.diagram != null && (
                <p className="muted small">Shared whiteboard ({describeShort(t.diagram)})</p>
              )}
            </div>
          )
        })}
        {streaming && showInterviewerText && (
          <div className="bubble interviewer">
            <span className="who">{interviewerName}</span>
            <p>{streaming}</p>
          </div>
        )}
        {notes}
        <div ref={bottom} />
      </div>
      {children && <div className="chat-compose">{children}</div>}
    </aside>
  )
}
