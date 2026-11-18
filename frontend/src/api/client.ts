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
}

export interface ApiKeyStatus {
  configured: boolean
  masked: string | null
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // non-JSON error body; keep the generic message
    }
    throw new ApiError(res.status, message)
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
}

export const api = {
  health: () => request<Health>('/api/health'),
  apiKeyStatus: () => request<ApiKeyStatus>('/api/settings/api-key'),
  setApiKey: (apiKey: string) =>
    request<ApiKeyStatus>('/api/settings/api-key', {
      method: 'PUT',
      body: JSON.stringify({ api_key: apiKey }),
    }),
  deleteApiKey: () => request<void>('/api/settings/api-key', { method: 'DELETE' }),
  taskModels: () => request<TaskModels>('/api/settings/models'),
  setTaskModels: (models: Partial<TaskModels>) =>
    request<TaskModels>('/api/settings/models', {
      method: 'PUT',
      body: JSON.stringify(models),
    }),
}
