import { cpp } from '@codemirror/lang-cpp'
import { go } from '@codemirror/lang-go'
import { java } from '@codemirror/lang-java'
import { javascript } from '@codemirror/lang-javascript'
import { python } from '@codemirror/lang-python'
import CodeMirror from '@uiw/react-codemirror'
import { useEffect, useState } from 'react'
import type { CodeLanguage } from '../api/client'

const EXTENSIONS: Record<CodeLanguage, () => ReturnType<typeof python>> = {
  python: () => python(),
  javascript: () => javascript(),
  typescript: () => javascript({ typescript: true }),
  java: () => java(),
  cpp: () => cpp(),
  go: () => go(),
}

function usePrefersDark() {
  const query = '(prefers-color-scheme: dark)'
  const [dark, setDark] = useState(() => window.matchMedia?.(query).matches ?? false)
  useEffect(() => {
    const mq = window.matchMedia?.(query)
    if (!mq) return
    const on = (e: MediaQueryListEvent) => setDark(e.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return dark
}

/** CodeMirror 6 editor (vault: Systems/Code Editor.md). Loaded lazily by ProblemPanel. */
export default function CodeEditor({
  value,
  language,
  onChange,
  readOnly = false,
}: {
  value: string
  language: CodeLanguage
  onChange: (v: string) => void
  readOnly?: boolean
}) {
  const dark = usePrefersDark()
  return (
    <CodeMirror
      value={value}
      height="100%"
      minHeight="320px"
      theme={dark ? 'dark' : 'light'}
      extensions={[EXTENSIONS[language]()]}
      onChange={onChange}
      readOnly={readOnly}
      basicSetup={{ autocompletion: false, foldGutter: false }}
      aria-label="Code editor"
    />
  )
}
