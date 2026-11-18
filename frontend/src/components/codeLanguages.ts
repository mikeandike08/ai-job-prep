import type { CodeLanguage } from '../api/client'

export const LANGUAGES: { id: CodeLanguage; label: string }[] = [
  { id: 'python', label: 'Python' },
  { id: 'javascript', label: 'JavaScript' },
  { id: 'typescript', label: 'TypeScript' },
  { id: 'java', label: 'Java' },
  { id: 'cpp', label: 'C++' },
  { id: 'go', label: 'Go' },
]

const COMMENT: Record<CodeLanguage, string> = {
  python: '# ',
  javascript: '// ',
  typescript: '// ',
  java: '// ',
  cpp: '// ',
  go: '// ',
}

export function starterCode(lang: CodeLanguage): string {
  return `${COMMENT[lang]}Write your solution here.\n`
}
