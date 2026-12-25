export type Role = 'listener' | 'analyst' | 'self_understanding' | 'worry' | 'decision' | 'general'
export type Technique =
  'reality_check' | 'limits' | 'action' | 'acceptance' | 'labeling' | 'reverse'
export type SensitiveCategory =
  'health' | 'relationships' | 'beliefs' | 'sexuality' | 'finances' | 'other'
export type MemoryStatus = 'active' | 'paused' | 'expired' | 'consent_withdrawn'

export type Resource = { name: string; contact: string }
export type Style = { role: Role; techniques: Technique[] }
export type ServiceInfo = {
  needs_invite: boolean
  is_open: boolean
  operator_contact: string | null
  is_reviewed: boolean
  ai: { is_language_model: boolean; is_self_hosted: boolean }
}
export type Account = {
  username: string
  locale: 'en' | 'fa'
  country: string | null
  telegram_linked: boolean
  telegram_available: boolean
  onboarded: boolean
  default_style: Style
  ai: { is_language_model: boolean; is_self_hosted: boolean }
}
export type Conversation = {
  id: string
  title: string
  role: Role
  techniques: Technique[]
  updated_at: string
}
export type Message = {
  id: string
  author: 'user' | 'assistant'
  content: string
  rating: -1 | 1 | null
  created_at: string
}
export type Memory = {
  id: string
  kind: 'user_statement' | 'observation' | 'hypothesis'
  content: string
  sensitive_category: SensitiveCategory | null
  expires_at: string | null
  created_at: string
  status: MemoryStatus
}
export type Goal = {
  id: string
  title: string
  next_step: string
  status: 'open' | 'done' | 'dropped'
  share_with_assistant: boolean
}
export type ExerciseKind = 'facts_and_guesses' | 'sort_the_worry' | 'weigh_a_decision'
export type Exercise = {
  id: string
  kind: ExerciseKind
  answers: Record<string, string>
  created_at: string
}
export type Report = {
  messages: number
  exercises: number
  goals_open: number
  goals_done: number
  tension: { average_before: number; average_after: number } | null
}
export type Companion = {
  enabled: boolean
  telegram: boolean
  every_days: number
  from_hour: number
  to_hour: number
  timezone: string
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number) {
    super(`HTTP ${status}`)
    this.status = status
  }
}

/** Called when the session has ended, wherever that is noticed. */
export const session = { onEnded: () => {} }

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { 'X-Wanger-Client': 'web', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0)
  }
  if (response.status === 401 && !path.startsWith('/auth/')) session.onEnded()
  if (!response.ok) throw new ApiError(response.status)
  return response
}

export async function api<T = void>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await request(method, path, body)
  return (response.status === 204 ? undefined : await response.json()) as T
}

export type ReplyEvent =
  | { event: 'accepted'; data: { id: string } }
  | { event: 'saved'; data: { id: string } }
  | { event: 'safety'; data: { tier: 'elevated' | 'crisis'; resources: Resource[] } }
  | { event: 'delta'; data: { text: string } }
  | { event: 'error'; data: { code: string } }

/** Send a request and yield its server-sent events as they arrive. */
export async function* streamReply(path: string, body?: unknown): AsyncGenerator<ReplyEvent> {
  const response = await request('POST', path, body)
  if (!response.body) throw new ApiError(0)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += value
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      const [event = '', data = ''] = block.split('\n')
      yield {
        event: event.slice('event: '.length),
        data: JSON.parse(data.slice('data: '.length)),
      } as ReplyEvent
    }
  }
}
