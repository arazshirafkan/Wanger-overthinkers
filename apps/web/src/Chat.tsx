import { useCallback, useEffect, useRef, useState } from 'react'
import {
  api,
  streamReply,
  type Account,
  type Conversation,
  type Message,
  type Resource,
  type Role,
  type Technique,
} from './api.ts'
import { useMessages } from './i18n.ts'
import { MemoryForm } from './MemoryForm.tsx'
import { errorText, onSubmit, useAction } from './helpers.ts'
import { Check, ErrorNote, ResourceList } from './ui.tsx'

type Style = { role: Role; techniques: Technique[] }
type Candidate = { content: string; kind: 'user_statement' | 'hypothesis'; messageId?: string }

export function Chat({ account }: { account: Account }) {
  const messages = useMessages()
  const text = messages.chat
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [current, setCurrent] = useState<string>()
  const [style, setStyle] = useState<Style>({ role: 'listener', techniques: [] })
  const [history, setHistory] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [reply, setReply] = useState<string>()
  const [resources, setResources] = useState<Resource[]>()
  const [failure, setFailure] = useState<string>()
  const [checkin, setCheckin] = useState<string | null>(null)
  const [candidates, setCandidates] = useState<Candidate[]>()
  const { error, run } = useAction()
  const end = useRef<HTMLDivElement>(null)
  // A reply that arrives after switching conversations must not land in the wrong one.
  const visible = useRef<string>(undefined)
  const isBusy = reply !== undefined

  const loadList = useCallback(async () => {
    setConversations(await api<Conversation[]>('GET', '/conversations'))
  }, [])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- state changes after the request
    loadList().catch(() => {})
    api<{ text: string | null }>('POST', '/companion/check-in').then(
      (result) => setCheckin((shown) => shown ?? result.text),
      () => {},
    )
  }, [loadList])
  useEffect(() => {
    // Braces matter: newer browsers return a promise here, which React would call as cleanup.
    void end.current?.scrollIntoView({ block: 'end' })
  }, [history, reply, resources])

  function show(id: string | undefined) {
    visible.current = id
    setCurrent(id)
    setHistory([])
    setReply(undefined)
    setResources(undefined)
    setFailure(undefined)
    setCandidates(undefined)
  }

  async function open(id: string) {
    show(id)
    const detail = await api<Conversation & { messages: Message[] }>('GET', `/conversations/${id}`)
    if (visible.current !== id) return
    setHistory(detail.messages)
    setStyle({ role: detail.role, techniques: detail.techniques })
    if (detail.messages.at(-1)?.author === 'user') setFailure(text.failed)
  }

  function changeStyle(next: Style) {
    setStyle(next)
    if (current) void run(() => api('PUT', `/conversations/${current}`, next))
  }

  async function receive(id: string, path: string, body?: unknown) {
    const isVisible = () => visible.current === id
    setFailure(undefined)
    setResources(undefined)
    setReply('')
    let received = ''
    try {
      for await (const { event, data } of streamReply(path, body)) {
        if (!isVisible()) continue
        if (event === 'accepted') {
          setDraft('')
          setHistory((now) => [...now, newMessage(data.id, 'user', draft)])
        } else if (event === 'safety') {
          setResources(data.resources)
        } else if (event === 'delta') {
          received += data.text
          setReply(received)
        } else if (event === 'saved') {
          setHistory((now) => [...now, newMessage(data.id, 'assistant', received.trim())])
        } else if (event === 'error') {
          setFailure(data.code === 'limit_reached' ? text.limit : text.failed)
        }
      }
    } catch (reason) {
      if (isVisible()) setFailure(errorText(messages, reason))
    }
    if (isVisible()) setReply(undefined)
    loadList().catch(() => {})
  }

  function send() {
    if (!draft.trim() || isBusy) return
    void run(async () => {
      let id = current
      if (!id) {
        id = (await api<Conversation>('POST', '/conversations', style)).id
        visible.current = id
        setCurrent(id)
      }
      await receive(id, `/conversations/${id}/messages`, { content: draft })
    })
  }

  function remove(id: string) {
    if (!confirm(text.confirmDelete)) return
    void run(async () => {
      await api('DELETE', `/conversations/${id}`)
      if (id === current) show(undefined)
      await loadList()
    })
  }

  function rate(message: Message, value: 1 | -1) {
    const rating = message.rating === value ? null : value
    void run(async () => {
      await api('PUT', `/conversations/${current}/messages/${message.id}/rating`, { rating })
      setHistory((now) => now.map((m) => (m.id === message.id ? { ...m, rating } : m)))
    })
  }

  function suggest() {
    void run(async () => {
      const path = `/conversations/${current}/memory-suggestions`
      const { suggestions } = await api<{ suggestions: string[] }>('POST', path)
      setCandidates(suggestions.map((content) => ({ content, kind: 'hypothesis' })))
    })
  }

  const dropCandidate = (index: number) => () =>
    setCandidates((now) => {
      const left = now?.filter((_, i) => i !== index)
      return left?.length ? left : undefined
    })

  const canRetry = failure && !isBusy && history.at(-1)?.author === 'user'
  return (
    <div className="chat">
      <nav className="conversations" aria-label={text.list}>
        <button type="button" className="primary" onClick={() => show(undefined)}>
          {text.new}
        </button>
        <ul className="plain">
          {conversations.map(({ id, title }) => (
            <li key={id} className="row">
              <button
                type="button"
                className="title"
                aria-current={id === current || undefined}
                onClick={() => void run(() => open(id))}
              >
                <bdi>{title || text.untitled}</bdi>
              </button>
              <button
                type="button"
                className="link"
                aria-label={`${messages.remove}: ${title || text.untitled}`}
                onClick={() => remove(id)}
              >
                <span aria-hidden="true">×</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <main>
        <div className="messages">
          {!account.ai.is_language_model && <p className="muted">{text.demo}</p>}
          {!account.ai.is_self_hosted && <p className="muted">{text.hosted}</p>}
          {history.length === 0 && !isBusy && <h1>{checkin ?? text.start}</h1>}
          {history.map((message) => (
            <article key={message.id} className={`message ${message.author}`}>
              <h2 className="hidden">{message.author === 'user' ? text.you : text.assistant}</h2>
              <p dir="auto">{message.content}</p>
              <div className="actions">
                {message.author === 'user' ? (
                  <button
                    type="button"
                    className="link"
                    onClick={() =>
                      setCandidates([
                        {
                          content: message.content.slice(0, 500),
                          kind: 'user_statement',
                          messageId: message.id,
                        },
                      ])
                    }
                  >
                    {text.remember}
                  </button>
                ) : (
                  ([1, -1] as const).map((value) => (
                    <button
                      key={value}
                      type="button"
                      className="link"
                      aria-pressed={message.rating === value}
                      onClick={() => rate(message, value)}
                    >
                      {value === 1 ? text.helpful : text.unhelpful}
                    </button>
                  ))
                )}
              </div>
            </article>
          ))}
          {isBusy && (
            <article className="message assistant" aria-busy="true">
              <p dir="auto">{reply || text.writing}</p>
            </article>
          )}
          {/* Announce finished replies once, not every streamed word. */}
          <p className="hidden" role="status">
            {!isBusy && history.at(-1)?.author === 'assistant' && history.at(-1)?.content}
          </p>
          {resources && (
            <aside className="help" aria-label={messages.help.title}>
              <p>{messages.help.text}</p>
              <ResourceList resources={resources} />
            </aside>
          )}
          {candidates?.length === 0 && <p role="status">{text.noSuggestions}</p>}
          {current &&
            candidates?.map((candidate, index) => (
              <MemoryForm
                key={candidate.messageId ?? candidate.content}
                content={candidate.content}
                kind={candidate.kind}
                source={{
                  source_conversation_id: current,
                  source_message_id: candidate.messageId,
                }}
                onDone={dropCandidate(index)}
                onCancel={dropCandidate(index)}
              />
            ))}
          {failure && <ErrorNote>{failure}</ErrorNote>}
          {error && <ErrorNote>{error}</ErrorNote>}
          {canRetry && (
            <button
              type="button"
              onClick={() => void receive(current!, `/conversations/${current}/reply`)}
            >
              {text.retry}
            </button>
          )}
          <div ref={end} />
        </div>

        <details>
          <summary>{text.options}</summary>
          <label className="inline">
            {text.role}
            <select
              value={style.role}
              onChange={(event) => changeStyle({ ...style, role: event.target.value as Role })}
            >
              {Object.entries(messages.roles).map(([role, name]) => (
                <option key={role} value={role}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <fieldset>
            <legend>{text.techniques}</legend>
            {(Object.keys(messages.techniqueNames) as Technique[]).map((technique) => (
              <Check
                key={technique}
                label={messages.techniqueNames[technique]}
                checked={style.techniques.includes(technique)}
                onChange={(isOn) =>
                  changeStyle({
                    ...style,
                    techniques: isOn
                      ? [...style.techniques, technique]
                      : style.techniques.filter((t) => t !== technique),
                  })
                }
              />
            ))}
          </fieldset>
          {account.ai.is_language_model && history.length > 0 && (
            <button type="button" onClick={suggest}>
              {text.suggest}
            </button>
          )}
        </details>

        {/* oxlint-disable-next-line react/refs -- `send` runs on submit, not during render */}
        <form className="composer" onSubmit={onSubmit(send)}>
          <textarea
            aria-label={text.placeholder}
            placeholder={text.placeholder}
            rows={2}
            maxLength={8000}
            dir="auto"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault()
                send()
              }
            }}
          />
          <button type="submit" className="primary" disabled={isBusy || !draft.trim()}>
            {text.send}
          </button>
        </form>
      </main>
    </div>
  )
}

function newMessage(id: string, author: Message['author'], content: string): Message {
  return { id, author, content, rating: null, created_at: new Date().toISOString() }
}
