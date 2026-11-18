import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Settings } from './Settings'

const MODELS = {
  resume_parse: { provider: 'anthropic', model: 'claude-opus-5-5', effort: 'medium' },
  persona_build: { provider: 'anthropic', model: 'claude-opus-5-5', effort: 'high' },
  interview_plan: { provider: 'anthropic', model: 'claude-opus-5-5', effort: 'medium' },
  interviewer_turn: { provider: 'anthropic', model: 'claude-opus-5-5', effort: 'low' },
  grade_report: { provider: 'anthropic', model: 'claude-opus-5-5', effort: 'high' },
}

const LOCAL = {
  running: true,
  detail: 'Ollama is running with 1 model(s).',
  installed: ['qwen3:8b'],
  ram_gb: 16,
  tier_label: '16 GB',
  tier_note: 'Usable.',
  suggested: [
    { tag: 'qwen3:8b', size_gb: 5.2, label: 'Qwen3 8B' },
    { tag: 'qwen3:14b', size_gb: 9.3, label: 'Qwen3 14B' },
  ],
  preset: 'best',
}

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }))
}

function mockBackend(onPut: (body: { api_key: string }) => Promise<Response>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    const url = String(input)
    if (url.endsWith('/api/settings/api-key') && init?.method === 'PUT') {
      return onPut(JSON.parse(String(init.body)))
    }
    if (url.endsWith('/api/settings/api-key')) return json({ configured: false, masked: null })
    if (url.endsWith('/api/settings/models')) return json(MODELS)
    if (url.endsWith('/api/local/status')) return json(LOCAL)
    if (url.endsWith('/api/local/preset')) return json(MODELS)
    if (url.endsWith('/api/voice/status'))
      return json({
        tts_installed: false, tts_running: false, tts_managed: true, tts_detail: '',
        stt_downloaded: false, stt_model: 'small.en',
      })
    if (url.endsWith('/api/settings/voice'))
      return json({ voice: 'af_heart', speech_speed: 1, stt_mode: 'auto', record_audio_default: false })
    return json({}, 404)
  })
}

describe('Settings', () => {
  it('saves a valid key and shows it masked', async () => {
    const fetchMock = mockBackend(() => json({ configured: true, masked: 'sk-ant-…3456' }))
    render(<Settings />)

    expect(await screen.findByText('No key set')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('API key'), 'sk-ant-test-123456')
    await userEvent.click(screen.getByRole('button', { name: 'Save key' }))

    expect(await screen.findByText('Connected')).toBeInTheDocument()
    expect(screen.getByText('sk-ant-…3456')).toBeInTheDocument()
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ api_key: 'sk-ant-test-123456' })
  })

  it('shows the backend error for a rejected key', async () => {
    mockBackend(() => json({ detail: 'The API key was rejected. Check it in Settings.' }, 400))
    render(<Settings />)

    await userEvent.type(await screen.findByLabelText('API key'), 'sk-ant-bad-0000000')
    await userEvent.click(screen.getByRole('button', { name: 'Save key' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('rejected')
    expect(screen.getByText('No key set')).toBeInTheDocument()
  })

  it('switches to free mode with an installed local model', async () => {
    const fetchMock = mockBackend(() => json({}))
    render(<Settings />)
    await userEvent.click(await screen.findByRole('radio', { name: /Free/ }))
    expect(screen.getByTestId('local-setup')).toHaveTextContent('Qwen3 14B')
    expect(screen.getByText('Installed')).toBeInTheDocument()
    expect(screen.getByLabelText('Local model')).toHaveValue('qwen3:8b')
    await userEvent.click(screen.getByRole('button', { name: 'Use Free' }))
    const put = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/api/local/preset'))
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ preset: 'free', local_model: 'qwen3:8b' })
    expect(await screen.findByText('Saved')).toBeInTheDocument()
  })

  it('lists a model picker for every task', async () => {
    mockBackend(() => json({}))
    render(<Settings />)
    expect(await screen.findByLabelText('Live interviewer')).toHaveValue('claude-opus-5-5')
    expect(screen.getAllByRole('combobox')).toHaveLength(5)
  })
})
