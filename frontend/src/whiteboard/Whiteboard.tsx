import '@excalidraw/excalidraw/index.css'
import { Excalidraw } from '@excalidraw/excalidraw'
import { type ComponentProps, useEffect, useMemo, useRef, useState } from 'react'
import type { BoardElement } from '../api/client'
import { boardKey } from './board'

type ExcalidrawProps = ComponentProps<typeof Excalidraw>

function prefersDark() {
  return (
    typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-color-scheme: dark)').matches
  )
}

/** The shared whiteboard (Excalidraw). Reports every real change (not pointer moves). */
export default function Whiteboard({
  initial,
  onChange,
  readOnly = false,
}: {
  initial: BoardElement[] | null
  onChange?: (elements: BoardElement[]) => void
  readOnly?: boolean
}) {
  const [dark, setDark] = useState(prefersDark)
  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)')
    const update = () => setDark(mq.matches)
    mq?.addEventListener('change', update)
    return () => mq?.removeEventListener('change', update)
  }, [])

  // Excalidraw reads initialData once, on mount.
  const initialData = useMemo(
    () =>
      ({
        elements: initial ?? [],
        appState: { viewBackgroundColor: 'transparent' },
        scrollToContent: true,
      }) as unknown as ExcalidrawProps['initialData'],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  )
  const last = useRef(boardKey(initial ?? []))

  return (
    <Excalidraw
      initialData={initialData}
      theme={dark ? 'dark' : 'light'}
      viewModeEnabled={readOnly}
      zenModeEnabled={false}
      UIOptions={{
        canvasActions: {
          loadScene: false,
          saveToActiveFile: false,
          export: false,
          toggleTheme: false,
          changeViewBackgroundColor: false,
        },
        tools: { image: false },
      }}
      onChange={(elements) => {
        if (!onChange) return
        const els = elements as unknown as BoardElement[]
        const key = boardKey(els)
        if (key === last.current) return // selection, scrolling, pointer moves
        last.current = key
        onChange(els)
      }}
    />
  )
}
