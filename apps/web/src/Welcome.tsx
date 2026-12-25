import { useState } from 'react'
import { api, type Role, type Style } from './api.ts'
import { onSubmit, useAction } from './helpers.ts'
import { useMessages } from './i18n.ts'
import { StyleFields } from './StyleFields.tsx'
import { ErrorNote } from './ui.tsx'

/** Optional first-run questions. Skipping is one click and has no disadvantage. */
export function Welcome({ initial, onDone }: { initial: Style; onDone: () => Promise<void> }) {
  const messages = useMessages()
  const text = messages.welcome
  const [style, setStyle] = useState(initial)
  const { busy, error, run } = useAction()

  function finish(chosen: Style) {
    void run(async () => {
      await api('PUT', '/account/style', chosen)
      await onDone()
    })
  }

  return (
    <main className="narrow">
      <h1>{text.title}</h1>
      <p>{text.text}</p>
      <form onSubmit={onSubmit(() => finish(style))}>
        <fieldset className="choices">
          <legend>{text.reason}</legend>
          {(Object.keys(text.reasons) as Role[]).map((role) => (
            <label key={role} className="check">
              <input
                type="radio"
                name="reason"
                checked={style.role === role}
                onChange={() => setStyle({ ...style, role })}
              />
              {text.reasons[role]}
            </label>
          ))}
        </fieldset>
        <details>
          <summary>{text.more}</summary>
          <StyleFields style={style} onChange={setStyle} />
        </details>
        {error && <ErrorNote>{error}</ErrorNote>}
        <div className="row">
          <button type="submit" className="primary" disabled={busy}>
            {text.start}
          </button>
          <button type="button" className="link" disabled={busy} onClick={() => finish(initial)}>
            {text.skip}
          </button>
        </div>
      </form>
    </main>
  )
}
