import { useCallback, useEffect, useState } from 'react'
import { api, type Memory, type SensitiveCategory } from './api.ts'
import { useMessages } from './i18n.ts'
import { MemoryForm } from './MemoryForm.tsx'
import { useAction } from './helpers.ts'
import { Check, ErrorNote } from './ui.tsx'

export function MemoryPage() {
  const messages = useMessages()
  const text = messages.memory
  const [memories, setMemories] = useState<Memory[]>()
  const [consents, setConsents] = useState<Partial<Record<SensitiveCategory, boolean>>>({})
  const [editing, setEditing] = useState<string>()
  const { error, run } = useAction()

  const load = useCallback(async () => {
    const [nextMemories, nextConsents] = await Promise.all([
      api<Memory[]>('GET', '/memories'),
      api<Record<SensitiveCategory, boolean>>('GET', '/consents'),
    ])
    setMemories(nextMemories)
    setConsents(nextConsents)
  }, [])
  // Load once; `run` is recreated on every render and is not a dependency.
  // oxlint-disable-next-line react/exhaustive-deps
  useEffect(() => void run(load), [load])

  function change(action: () => Promise<void>) {
    void run(async () => {
      await action()
      await load()
    })
  }

  function togglePause(memory: Memory) {
    change(() =>
      api('PUT', `/memories/${memory.id}`, {
        content: memory.content,
        sensitivity: memory.sensitive_category ? 'sensitive' : 'normal',
        sensitive_category: memory.sensitive_category,
        expires_at: memory.expires_at,
        paused: memory.status !== 'paused',
      }),
    )
  }

  const closeForm = () => setEditing(undefined)
  const saved = () => {
    closeForm()
    void run(load)
  }

  return (
    <main className="narrow">
      <h1>{text.title}</h1>
      <p>{text.text}</p>
      {error && <ErrorNote>{error}</ErrorNote>}
      {editing === 'new' ? (
        <MemoryForm onDone={saved} onCancel={closeForm} />
      ) : (
        <button type="button" className="primary" onClick={() => setEditing('new')}>
          {text.add}
        </button>
      )}
      {memories?.length === 0 && <p className="muted">{text.empty}</p>}
      <ul className="plain">
        {memories?.map((memory) => (
          <li key={memory.id}>
            {editing === memory.id ? (
              <MemoryForm existing={memory} onDone={saved} onCancel={closeForm} />
            ) : (
              <article className="card">
                <p dir="auto">{memory.content}</p>
                <p className="muted">
                  {text.status[memory.status]}
                  {memory.sensitive_category &&
                    ` · ${messages.categories[memory.sensitive_category]}`}
                  {memory.kind === 'hypothesis' && ` · ${text.guess}`}
                </p>
                <div className="row">
                  {memory.kind === 'hypothesis' && (
                    <button
                      type="button"
                      onClick={() => change(() => api('POST', `/memories/${memory.id}/confirm`))}
                    >
                      {text.confirm}
                    </button>
                  )}
                  <button type="button" onClick={() => setEditing(memory.id)}>
                    {text.edit}
                  </button>
                  {(memory.status === 'active' || memory.status === 'paused') && (
                    <button type="button" onClick={() => togglePause(memory)}>
                      {memory.status === 'paused' ? text.resume : text.pause}
                    </button>
                  )}
                  <button
                    type="button"
                    className="danger"
                    onClick={() => change(() => api('DELETE', `/memories/${memory.id}`))}
                  >
                    {messages.remove}
                  </button>
                </div>
              </article>
            )}
          </li>
        ))}
      </ul>
      <p className="muted">{text.deleteNote}</p>

      <h2>{text.consentTitle}</h2>
      <p>{text.consentText}</p>
      {(Object.keys(messages.categories) as SensitiveCategory[]).map((category) => (
        <Check
          key={category}
          label={messages.categories[category]}
          checked={consents[category] ?? false}
          onChange={(granted) => change(() => api('PUT', `/consents/${category}`, { granted }))}
        />
      ))}
    </main>
  )
}
