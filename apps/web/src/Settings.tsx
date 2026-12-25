import { useContext, useEffect, useState } from 'react'
import { api, type Account, type Companion } from './api.ts'
import { LocaleContext, useMessages, type Locale } from './i18n.ts'
import { onSubmit, useAction } from './helpers.ts'
import { StyleFields } from './StyleFields.tsx'
import { Check, CountrySelect, ErrorNote, Field, LocaleSelect } from './ui.tsx'

type Props = {
  account: Account
  onChanged: () => Promise<void>
  onSignedOut: () => void
  onPrivacy: () => void
}

export function Settings({ account, onChanged, onSignedOut, onPrivacy }: Props) {
  const messages = useMessages()
  const text = messages.settings
  const locale = useContext(LocaleContext)
  const { error, run } = useAction()

  function saveProfile(next: { locale: Locale; country: string | null }) {
    void run(async () => {
      await api('PUT', '/account/profile', next)
      await onChanged()
    })
  }

  return (
    <main className="narrow">
      <h1>{text.title}</h1>
      <p>
        {text.signedInAs} <bdi>{account.username}</bdi>
      </p>
      {error && <ErrorNote>{error}</ErrorNote>}
      <LocaleSelect onChange={(next) => saveProfile({ locale: next, country: account.country })} />
      <CountrySelect
        label={text.country}
        none={text.noCountry}
        value={account.country ?? ''}
        onChange={(country) => saveProfile({ locale, country: country || null })}
      />

      <h2>{text.style}</h2>
      <p>{text.styleText}</p>
      <StyleFields
        style={account.default_style}
        onChange={(style) =>
          void run(async () => {
            await api('PUT', '/account/style', style)
            await onChanged()
          })
        }
      />

      <CompanionSettings telegramLinked={account.telegram_linked} />
      <TelegramSettings account={account} onChanged={onChanged} />

      <h2>{text.data}</h2>
      <div className="row">
        <button type="button" onClick={onPrivacy}>
          {messages.privacy.title}
        </button>
        <a className="button" href="/api/account/export" download>
          {text.exportJson}
        </a>
        <a className="button" href="/api/account/export?format=markdown" download>
          {text.exportMarkdown}
        </a>
      </div>

      <h2>{text.session}</h2>
      <div className="row">
        {(['sign-out', 'sign-out-everywhere'] as const).map((path) => (
          <button
            key={path}
            type="button"
            onClick={() =>
              void run(async () => {
                await api('POST', `/auth/${path}`)
                onSignedOut()
              })
            }
          >
            {path === 'sign-out' ? text.signOut : text.signOutAll}
          </button>
        ))}
      </div>

      <LeaveForm onLeft={onSignedOut} />
    </main>
  )
}

function CompanionSettings({ telegramLinked }: { telegramLinked: boolean }) {
  const messages = useMessages()
  const text = messages.settings
  const [companion, setCompanion] = useState<Companion>()
  const [isSaved, setIsSaved] = useState(false)
  const { busy, error, run } = useAction()

  useEffect(() => {
    api<Companion>('GET', '/companion').then(setCompanion, () => {})
  }, [])
  if (!companion) return null

  function set(change: Partial<Companion>) {
    setCompanion((current) => current && { ...current, ...change })
    setIsSaved(false)
  }
  function save() {
    void run(async () => {
      const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone
      await api('PUT', '/companion', { ...companion, timezone })
      setIsSaved(true)
    })
  }

  return (
    <form onSubmit={onSubmit(save)}>
      <h2>{text.companion}</h2>
      <p>{text.companionText}</p>
      <Check
        label={text.companionOn}
        checked={companion.enabled}
        onChange={(enabled) => set({ enabled })}
      />
      {companion.enabled && (
        <>
          <Field
            label={text.everyDays}
            type="number"
            min={1}
            max={30}
            value={String(companion.every_days)}
            onChange={(value) => set({ every_days: Number(value) })}
          />
          <Field
            label={text.fromHour}
            type="number"
            min={0}
            max={23}
            value={String(companion.from_hour)}
            onChange={(value) => set({ from_hour: Number(value) })}
          />
          <Field
            label={text.toHour}
            type="number"
            min={companion.from_hour + 1}
            max={24}
            value={String(companion.to_hour)}
            onChange={(value) => set({ to_hour: Number(value) })}
          />
          {telegramLinked && (
            <Check
              label={text.viaTelegram}
              checked={companion.telegram}
              onChange={(telegram) => set({ telegram })}
            />
          )}
        </>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      <button type="submit" disabled={busy}>
        {messages.save}
      </button>{' '}
      <span role="status">{isSaved && messages.saved}</span>
    </form>
  )
}

function TelegramSettings({ account, onChanged }: Pick<Props, 'account' | 'onChanged'>) {
  const text = useMessages().settings
  const [code, setCode] = useState<{ code: string; url: string | null }>()
  const { busy, error, run } = useAction()

  return (
    <section>
      <h2>{text.telegram}</h2>
      {!account.telegram_available && <p className="muted">{text.telegramOff}</p>}
      {account.telegram_available && <p>{text.telegramText}</p>}
      {account.telegram_linked && (
        <>
          <p>{text.linked}</p>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                await api('DELETE', '/account/telegram')
                await onChanged()
              })
            }
          >
            {text.unlink}
          </button>
        </>
      )}
      {account.telegram_available && !account.telegram_linked && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              setCode(await api<{ code: string; url: string | null }>('POST', '/account/telegram'))
            })
          }
        >
          {text.link}
        </button>
      )}
      {code && !account.telegram_linked && (
        <div className="card">
          <p>{text.linkSteps}</p>
          <code className="code" dir="ltr">
            /link {code.code}
          </code>
          {code.url && (
            <a href={code.url} target="_blank" rel="noreferrer">
              {text.openBot}
            </a>
          )}
        </div>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
    </section>
  )
}

function LeaveForm({ onLeft }: { onLeft: () => void }) {
  const text = useMessages().settings
  const [password, setPassword] = useState('')
  const { busy, error, run } = useAction((status) =>
    status === 403 ? text.wrongPassword : undefined,
  )
  function leave(path: 'deactivate' | 'delete') {
    void run(async () => {
      await api('POST', `/account/${path}`, { password })
      onLeft()
    })
  }
  return (
    <form onSubmit={onSubmit(() => leave('deactivate'))}>
      <h2>{text.danger}</h2>
      <p>{text.deactivateText}</p>
      <p>{text.deleteText}</p>
      <Field
        label={text.confirmPassword}
        type="password"
        dir="ltr"
        autoComplete="current-password"
        value={password}
        onChange={setPassword}
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="row">
        <button type="submit" disabled={busy}>
          {text.deactivate}
        </button>
        <button
          type="button"
          className="danger"
          disabled={busy || !password}
          onClick={() => {
            if (confirm(text.confirmDelete)) leave('delete')
          }}
        >
          {text.deleteAccount}
        </button>
      </div>
    </form>
  )
}
