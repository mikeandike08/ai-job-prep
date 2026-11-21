// Typed wrapper around the FastAPI backend. All calls go through /api (proxied in dev).

export type Task =
  | 'resume_parse'
  | 'persona_build'
  | 'interview_plan'
  | 'interviewer_turn'
  | 'grade_report'

export type Effort = 'low' | 'medium' | 'high' | 'xhigh' | 'max'

export interface TaskModel {
  provider: string
  model: string
  effort: Effort | null
}

export type TaskModels = Record<Task, TaskModel>

export interface Health {
  status: string
  version: string
  database: string
  demo_llm: boolean
}

export interface ApiKeyStatus {
  configured: boolean
  masked: string | null
}

export interface Resume {
  id: string
  file_name: string
  parsed_profile: ResumeProfile | null
  created_at: string
}

export interface ResumeProfile {
  name: string
  headline: string
  seniority: string
  skills: string[]
  experience: { title: string; company: string; dates: string; highlights: string[] }[]
  projects: { name: string; description: string }[]
  education: { institution: string; degree: string; dates: string }[]
}

export interface Job {
  id: string
  company: string | null
  role_title: string | null
  description: string | null
  created_at: string
  has_persona: boolean
}

export interface JobIn {
  company?: string
  role_title?: string
  description?: string
}

export interface Persona {
  id: string
  job_id: string
  content_md: string
  research_sources: string[]
  provider: string
  model: string
  user_edited: boolean
  created_at: string
}

export type InterviewType = 'behavioral' | 'technical' | 'both' | 'coding' | 'system_design'
export type CodeLanguage = 'python' | 'javascript' | 'typescript' | 'java' | 'cpp' | 'go'

export interface CodingProblem {
  id?: string
  title: string
  statement: string
  examples: { input: string; output: string; explanation: string }[]
  constraints: string[]
  starters?: Partial<Record<CodeLanguage, string>>
  source?: 'generated' | 'bank'
  test_count?: number
  verified?: boolean
  leetcode?: { number: number; slug: string; variant: boolean; url: string } | null
}

/** A system design prompt (the interviewer's expectations stay on the server). */
export interface DesignProblem {
  kind: 'design'
  id: string
  title: string
  prompt: string
  source: 'generated' | 'bank'
  tags: string[]
}

/** Whiteboard elements, as Excalidraw stores them (we only rely on these fields). */
export interface BoardElement {
  id: string
  type: string
  version: number
  isDeleted?: boolean
  [key: string]: unknown
}

export type ProblemStyle = 'mix' | 'tailored' | 'classic'
export type Difficulty = 'easy' | 'medium' | 'hard'

export interface Interview {
  id: string
  job_id: string | null
  company: string | null
  role_title: string | null
  type: InterviewType
  difficulty: Difficulty
  planned_minutes: number
  status: 'setup' | 'live' | 'completed' | 'abandoned'
  record_audio: boolean
  include_coding: boolean
  problem: CodingProblem | DesignProblem | null
  interviewer_name?: string | null
  cost_usd: number
  report_score: number | null
  report_partial: boolean | null
  started_at: string | null
  ended_at: string | null
  created_at: string
}

export interface Turn {
  seq: number
  speaker: 'interviewer' | 'candidate'
  text: string
  created_at: string
  code_snapshot?: string | null
  code_language?: CodeLanguage | null
  diagram?: BoardElement[] | null
}

export interface Clock {
  used_min: number
  planned_min: number
  phase: 'normal' | 'wrap_up' | 'time_up'
}

export interface InterviewIn {
  job_id: string
  type: InterviewType
  difficulty: Difficulty
  planned_minutes: number
  record_audio?: boolean
  include_coding?: boolean
  problem_style?: ProblemStyle
}

export type Preset = 'best' | 'hybrid' | 'free'

export interface SuggestedModel {
  tag: string
  size_gb: number
  label: string
}

export interface LocalStatus {
  running: boolean
  detail: string
  installed: string[]
  ram_gb: number | null
  tier_label: string
  tier_note: string
  suggested: SuggestedModel[]
  preset: Preset | null
}

export interface PullProgress {
  status?: string
  total?: number
  completed?: number
  error?: string
}

export interface DimensionResult {
  name: string
  group: 'behavioral' | 'technical' | 'resume' | 'coding' | 'design'
  score: number | null
  evidence: string
  comment: string
}

export interface Report {
  id: string
  interview_id: string
  rubric_version: string
  overall_score: number
  scores: Record<string, DimensionResult>
  strengths: { title: string; quote: string; why: string }[]
  improvements: { title: string; quote: string; suggestion: string; better_answer: string }[]
  summary: string
  question_notes: { question: string; note: string }[]
  next_focus: string[]
  final_code: { language: string; code: string } | null
  final_diagram?: BoardElement[] | null
  provider: string
  model: string
  partial: boolean
  created_at: string
}

export interface ProgressPoint {
  interview_id: string
  date: string
  company: string | null
  role_title: string | null
  type: InterviewType
  difficulty: Difficulty
  overall_score: number
  scores: Record<string, number | null>
  grader: string
  rubric_version: string
  partial: boolean
}

export interface VoiceStatus {
  tts_installed: boolean
  tts_running: boolean
  tts_managed: boolean
  tts_detail: string
  stt_downloaded: boolean
  stt_model: string
}

export interface VoiceSettings {
  voice: string
  speech_speed: number
  stt_mode: 'auto' | 'push_to_talk'
  record_audio_default: boolean
  review_transcript: boolean
}

export interface VoiceOption {
  id: string
  grade: string | null
}

export interface UsageSummary {
  this_month_usd: number
  all_time_usd: number
  budget_usd: number | null
  budget_state: 'none' | 'ok' | 'near' | 'over'
  months: { month: string; cost_usd: number; calls: number }[]
  tasks: { task: string; cost_usd: number; calls: number }[]
  interviews: { interview_id: string; label: string; date: string; cost_usd: number }[]
  avg_per_interview_usd: number | null
  local_calls: number
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const UNAUTHORIZED_EVENT = 'jobprep:unauthorized'

export interface Account {
  id: string
  name: string
  email: string | null
}

/** `local`: the desktop app or your own Docker (no sign-in). `hosted`: accounts. */
export interface Me {
  mode: 'local' | 'hosted'
  signup_open: boolean
  user: Account | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = init?.body instanceof FormData
  const res = await fetch(path, {
    ...init,
    headers: isForm ? init?.headers : { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // non-JSON error body; keep the generic message
    }
    // A session that ended (signed out elsewhere, expired): let the app show sign-in.
    if (res.status === 401 && !path.startsWith('/api/auth/')) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }
    throw new ApiError(res.status, message)
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
}

function audioForm(audio: Blob): FormData {
  const body = new FormData()
  const ext = audio.type.includes('mp4') ? 'm4a' : audio.type.includes('ogg') ? 'ogg' : 'webm'
  body.append('file', audio, `answer.${ext}`)
  return body
}

export const api = {
  me: () => request<Me>('/api/auth/me'),
  signup: (email: string, password: string) =>
    request<Me>('/api/auth/signup', { method: 'POST', body: JSON.stringify({ email, password }) }),
  login: (email: string, password: string) =>
    request<Me>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
  deleteAccount: (password: string) =>
    request<void>('/api/auth/account', { method: 'DELETE', body: JSON.stringify({ password }) }),
  health: () => request<Health>('/api/health'),
  apiKeyStatus: () => request<ApiKeyStatus>('/api/settings/api-key'),
  setApiKey: (apiKey: string) =>
    request<ApiKeyStatus>('/api/settings/api-key', {
      method: 'PUT',
      body: JSON.stringify({ api_key: apiKey }),
    }),
  deleteApiKey: () => request<void>('/api/settings/api-key', { method: 'DELETE' }),
  taskModels: () => request<TaskModels>('/api/settings/models'),
  activeResume: () => request<Resume | null>('/api/resumes/active'),
  uploadResume: (file: File) => {
    const body = new FormData()
    body.append('file', file)
    return request<Resume>('/api/resumes', { method: 'POST', body })
  },
  jobs: () => request<Job[]>('/api/jobs'),
  createJob: (job: JobIn) =>
    request<Job>('/api/jobs', { method: 'POST', body: JSON.stringify(job) }),
  job: (id: string) => request<Job>(`/api/jobs/${id}`),
  persona: (jobId: string) => request<Persona | null>(`/api/jobs/${jobId}/persona`),
  buildPersona: (jobId: string) =>
    request<Persona>(`/api/jobs/${jobId}/persona`, { method: 'POST' }),
  savePersona: (jobId: string, contentMd: string) =>
    request<Persona>(`/api/jobs/${jobId}/persona`, {
      method: 'PUT',
      body: JSON.stringify({ content_md: contentMd }),
    }),
  interviews: () => request<Interview[]>('/api/interviews'),
  createInterview: (body: InterviewIn) =>
    request<Interview>('/api/interviews', { method: 'POST', body: JSON.stringify(body) }),
  interview: (id: string) => request<Interview & { turns: Turn[] }>(`/api/interviews/${id}`),
  report: (id: string) => request<Report | null>(`/api/interviews/${id}/report`),
  createReport: (id: string, regenerate = false) =>
    request<Report>(`/api/interviews/${id}/report${regenerate ? '?regenerate=true' : ''}`, {
      method: 'POST',
    }),
  progress: () => request<ProgressPoint[]>('/api/progress'),
  voiceStatus: () => request<VoiceStatus>('/api/voice/status'),
  startVoice: () => request<VoiceStatus>('/api/voice/start', { method: 'POST' }),
  voices: () => request<VoiceOption[]>('/api/voice/voices'),
  voiceSettings: () => request<VoiceSettings>('/api/settings/voice'),
  setVoiceSettings: (v: VoiceSettings) =>
    request<VoiceSettings>('/api/settings/voice', { method: 'PUT', body: JSON.stringify(v) }),
  /** Transcribe an answer, or (save: false) one piece of an answer still being spoken. */
  transcribe: (
    interviewId: string,
    audio: Blob,
    opts: { save?: boolean; previous?: string } = {},
  ) => {
    const body = audioForm(audio)
    if (opts.previous) body.append('previous', opts.previous)
    const query = opts.save === false ? '?save=false' : ''
    return request<{ text: string; audio_ref: string | null }>(
      `/api/interviews/${interviewId}/transcribe${query}`,
      { method: 'POST', body },
    )
  },
  /** Keep a whole answer's recording (only kept when the interview records audio). */
  saveRecording: (interviewId: string, audio: Blob) =>
    request<{ audio_ref: string | null }>(`/api/interviews/${interviewId}/recording`, {
      method: 'POST',
      body: audioForm(audio),
    }),
  usage: () => request<UsageSummary>('/api/usage/summary'),
  setBudget: (usd: number | null) =>
    request<{ monthly_budget_usd: number | null }>('/api/usage/budget', {
      method: 'PUT',
      body: JSON.stringify({ monthly_budget_usd: usd }),
    }),
  deleteInterview: (id: string) => request<void>(`/api/interviews/${id}`, { method: 'DELETE' }),
  deleteAllData: () =>
    request<void>('/api/data', { method: 'DELETE', body: JSON.stringify({ confirm: 'DELETE' }) }),
  localStatus: () => request<LocalStatus>('/api/local/status'),
  setPreset: (preset: Preset, localModel?: string) =>
    request<TaskModels>('/api/local/preset', {
      method: 'PUT',
      body: JSON.stringify({ preset, local_model: localModel }),
    }),
  setTaskModels: (models: Partial<TaskModels>) =>
    request<TaskModels>('/api/settings/models', {
      method: 'PUT',
      body: JSON.stringify(models),
    }),
}

export function interviewSocketUrl(id: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}/api/interviews/${id}/ws`
}

/** Fetch synthesized speech for one sentence as an audio blob (WAV). */
export async function speak(text: string, signal?: AbortSignal): Promise<Blob> {
  const res = await fetch('/api/voice/speak', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  })
  if (!res.ok) {
    let message = 'The voice service couldn’t speak.'
    try {
      const b = await res.json()
      if (typeof b.detail === 'string') message = b.detail
    } catch {
      // keep generic message
    }
    throw new ApiError(res.status, message)
  }
  return res.blob()
}

/** Stream NDJSON progress lines from a POST endpoint. */
export async function streamProgress(
  path: string,
  onLine: (p: { status?: string; error?: string }) => void,
) {
  const res = await fetch(path, { method: 'POST' })
  if (!res.ok || !res.body) throw new ApiError(res.status, 'Request failed to start.')
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let nl
    while ((nl = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, nl).trim()
      buf = buf.slice(nl + 1)
      if (!line) continue
      const p = JSON.parse(line) as { status?: string; error?: string }
      if (p.error) throw new ApiError(500, p.error)
      onLine(p)
    }
  }
}

/** Download a local model, reporting Ollama's progress lines as they arrive. */
export async function pullModel(model: string, onProgress: (p: PullProgress) => void) {
  const res = await fetch('/api/local/pull', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model }),
  })
  if (!res.ok || !res.body) throw new ApiError(res.status, 'Download failed to start.')
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let nl
    while ((nl = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, nl).trim()
      buf = buf.slice(nl + 1)
      if (!line) continue
      const p = JSON.parse(line) as PullProgress
      if (p.error) throw new ApiError(500, p.error)
      onProgress(p)
    }
  }
}

export function isDesignProblem(p: CodingProblem | DesignProblem | null): p is DesignProblem {
  return !!p && 'kind' in p && p.kind === 'design'
}

const TYPE_LABELS: Record<string, string> = {
  behavioral: 'behavioral',
  technical: 'technical',
  both: 'behavioral + technical',
  coding: 'coding',
  system_design: 'system design',
}

/** Lower-case label for an interview type, e.g. "system design". */
export function typeLabel(type: string): string {
  return TYPE_LABELS[type] ?? type
}
