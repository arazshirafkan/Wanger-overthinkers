import { useContext, useState } from 'react'
import { ApiError, api } from './api.ts'
import { LocaleContext, useMessages } from './i18n.ts'
import { guessCountry, onSubmit, useAction } from './helpers.ts'
import { Check, CountrySelect, ErrorNote, Field } from './ui.tsx'

type Mode = 'signIn' | 'signUp' | 'recover'

type Props = { onSignedIn: () => void; onPrivacy: () => void }

export function Auth({ onSignedIn, onPrivacy }: Props) {
  const messages = useMessages()
  const text = messages.auth
  const locale = useContext(LocaleContext)
  const [mode, setMode] = useState<Mode>('signIn')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [invite, setInvite] = useState('')
  const [oldCode, setOldCode] = useState('')
  const [country, setCountry] = useState(() =>
    guessCountry(Intl.DateTimeFormat().resolvedOptions().timeZone),
  )
  const [isAdult, setIsAdult] = useState(false)
  const [newCode, setNewCode] = useState<string>()
  const [isDeactivated, setIsDeactivated] = useState(false)
  const { busy, error, run } = useAction((status) => {
    if (status === 401) return mode === 'recover' ? text.wrongCode : text.wrong
    if (status === 403) return text.closed
    if (status === 409) return text.taken
    if (status === 422) return text.invalid
  })

  function submit(reactivate = false) {
    void run(async () => {
      if (mode === 'signIn') {
        try {
          await api('POST', '/auth/sign-in', { username, password, reactivate })
        } catch (reason) {
          if (!(reason instanceof ApiError && reason.status === 409)) throw reason
          setIsDeactivated(true)
          return
        }
        onSignedIn()
        return
      }
      const result =
        mode === 'signUp'
          ? await api<{ recovery_code: string }>('POST', '/auth/sign-up', {
              username,
              password,
              locale,
              country: country || null,
              is_adult: isAdult,
              invite_code: invite || null,
            })
          : await api<{ recovery_code: string }>('POST', '/auth/recover', {
              username,
              recovery_code: oldCode,
              new_password: password,
            })
      setNewCode(result.recovery_code)
    })
  }

  function switchTo(next: Mode) {
    setMode(next)
    setIsDeactivated(false)
  }

  if (newCode) {
    return (
      <section className="card">
        <h2>{text.codeTitle}</h2>
        <p>{text.codeText}</p>
        <code className="code" dir="ltr">
          {newCode}
        </code>
        <button
          type="button"
          className="primary"
          onClick={() => {
            setNewCode(undefined)
            if (mode === 'signUp') onSignedIn()
            else switchTo('signIn')
          }}
        >
          {text.codeDone}
        </button>
      </section>
    )
  }

  const title = { signIn: text.signIn, signUp: text.signUp, recover: text.reset }[mode]
  return (
    <section className="card">
      <h2>{title}</h2>
      <form onSubmit={onSubmit(() => submit(isDeactivated))}>
        <Field
          label={text.username}
          value={username}
          onChange={setUsername}
          autoComplete="username"
          dir="ltr"
          hint={mode === 'signUp' ? text.usernameHint : undefined}
        />
        {mode === 'recover' && (
          <Field label={text.recoveryCode} value={oldCode} onChange={setOldCode} dir="ltr" />
        )}
        <Field
          label={mode === 'recover' ? text.newPassword : text.password}
          value={password}
          onChange={setPassword}
          type="password"
          dir="ltr"
          autoComplete={mode === 'signIn' ? 'current-password' : 'new-password'}
          hint={mode === 'signIn' ? undefined : text.passwordHint}
        />
        {mode === 'signUp' && (
          <>
            <Field
              label={text.invite}
              value={invite}
              onChange={setInvite}
              required={false}
              dir="ltr"
            />
            <CountrySelect
              label={messages.settings.country}
              none={messages.settings.noCountry}
              value={country}
              onChange={setCountry}
            />
            <Check label={text.adult} checked={isAdult} onChange={setIsAdult} required />
            <p className="muted">
              {text.privacy}{' '}
              <button type="button" className="link" onClick={onPrivacy}>
                {messages.privacy.title}
              </button>
            </p>
          </>
        )}
        {isDeactivated && <p role="status">{text.deactivated}</p>}
        {error && <ErrorNote>{error}</ErrorNote>}
        <button type="submit" className="primary" disabled={busy}>
          {isDeactivated ? text.reactivate : title}
        </button>
      </form>
      <div className="row">
        {(['signIn', 'signUp', 'recover'] as const)
          .filter((other) => other !== mode)
          .map((other) => (
            <button key={other} type="button" className="link" onClick={() => switchTo(other)}>
              {text[other]}
            </button>
          ))}
      </div>
    </section>
  )
}
