import { useState } from 'react'
import { api, type Memory, type SensitiveCategory } from './api.ts'
import { useMessages } from './i18n.ts'
import { onSubmit, useAction } from './helpers.ts'
import { Check, ErrorNote, Field } from './ui.tsx'

type Props = {
  content?: string
  existing?: Memory
  /** Provenance of a new memory. */
  source?: { source_conversation_id: string; source_message_id?: string }
  kind?: 'user_statement' | 'hypothesis'
  onDone: () => void
  onCancel: () => void
}

/** Create or correct a memory. Sensitivity is never preselected for a new one. */
export function MemoryForm({ content: initial, existing, source, kind, onDone, onCancel }: Props) {
  const messages = useMessages()
  const text = messages.memory
  const [content, setContent] = useState(existing?.content ?? initial ?? '')
  const [sensitivity, setSensitivity] = useState<'' | 'normal' | SensitiveCategory>(
    existing ? (existing.sensitive_category ?? 'normal') : '',
  )
  const [consent, setConsent] = useState(false)
  const [expires, setExpires] = useState(existing?.expires_at?.slice(0, 10) ?? '')
  const { busy, error, run } = useAction()
  const isSensitive = sensitivity !== '' && sensitivity !== 'normal'

  function save() {
    void run(async () => {
      if (isSensitive) await api('PUT', `/consents/${sensitivity}`, { granted: true })
      const fields = {
        content,
        sensitivity: isSensitive ? 'sensitive' : 'normal',
        sensitive_category: isSensitive ? sensitivity : null,
        expires_at: expires ? new Date(`${expires}T23:59:59`).toISOString() : null,
      }
      if (existing) {
        const paused = existing.status === 'paused'
        await api('PUT', `/memories/${existing.id}`, { ...fields, paused })
      } else {
        // Text the user changed is the user's own statement, no longer the AI's guess.
        const finalKind = content === initial ? kind : 'user_statement'
        await api('POST', '/memories', { ...fields, ...source, kind: finalKind })
      }
      onDone()
    })
  }

  return (
    <form className="card" onSubmit={onSubmit(save)}>
      <label className="field">
        {text.content}
        <textarea
          required
          maxLength={500}
          rows={3}
          dir="auto"
          value={content}
          onChange={(event) => setContent(event.target.value)}
        />
      </label>
      <label className="field">
        {text.sensitivity}
        <select
          required
          value={sensitivity}
          onChange={(event) => {
            setSensitivity(event.target.value as typeof sensitivity)
            setConsent(false)
          }}
        >
          <option value="" disabled>
            {text.chooseSensitivity}
          </option>
          <option value="normal">{text.normal}</option>
          {Object.entries(messages.categories).map(([category, name]) => (
            <option key={category} value={category}>
              {name}
            </option>
          ))}
        </select>
        <small className="muted">{text.unsure}</small>
      </label>
      {isSensitive && (
        <Check label={text.consent} checked={consent} onChange={setConsent} required />
      )}
      <Field
        label={text.expires}
        type="date"
        value={expires}
        onChange={setExpires}
        required={false}
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="row">
        <button type="submit" className="primary" disabled={busy}>
          {messages.save}
        </button>
        <button type="button" onClick={onCancel}>
          {messages.cancel}
        </button>
      </div>
    </form>
  )
}
