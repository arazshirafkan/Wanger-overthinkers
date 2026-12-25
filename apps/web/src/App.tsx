import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, session, type Account } from './api.ts'
import { Auth } from './Auth.tsx'
import { Chat } from './Chat.tsx'
import { LocaleContext, locales, pickLocale } from './i18n.ts'
import { MemoryPage } from './MemoryPage.tsx'
import { Privacy } from './Privacy.tsx'
import { Progress } from './Progress.tsx'
import { Settings } from './Settings.tsx'
import { Welcome } from './Welcome.tsx'
import { errorText } from './helpers.ts'
import { ErrorNote, HelpPanel, LocaleSelect } from './ui.tsx'

type Page = 'chat' | 'progress' | 'memory' | 'settings' | 'privacy'

export function App() {
  const [locale, setLocale] = useState(() => pickLocale(navigator.languages))
  // undefined: not known yet; null: signed out
  const [account, setAccount] = useState<Account | null>()
  const [failure, setFailure] = useState<unknown>()
  const [page, setPage] = useState<Page>('chat')
  const [isHelpOpen, setIsHelpOpen] = useState(false)
  const { dir, messages } = locales[locale]

  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = dir
  }, [locale, dir])

  const signedOut = useCallback(() => {
    setAccount(null)
    setPage('chat')
  }, [])
  const loadAccount = useCallback(async () => {
    try {
      const next = await api<Account>('GET', '/account')
      setAccount(next)
      setLocale(next.locale)
      setFailure(undefined)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) signedOut()
      else setFailure(reason)
    }
  }, [signedOut])
  useEffect(() => {
    session.onEnded = signedOut
    // oxlint-disable-next-line react/set-state-in-effect -- state changes after the request
    void loadAccount()
  }, [loadAccount, signedOut])

  return (
    <LocaleContext value={locale}>
      <header>
        <span className="brand" dir="ltr">
          Wanger Overthinkers
        </span>
        {account?.onboarded && (
          <nav className="row">
            {(['chat', 'progress', 'memory', 'settings'] as const).map((name) => (
              <button
                key={name}
                type="button"
                className="link"
                aria-current={page === name ? 'page' : undefined}
                onClick={() => setPage(name)}
              >
                {messages.nav[name]}
              </button>
            ))}
          </nav>
        )}
        {!account && <LocaleSelect onChange={setLocale} />}
        <button
          type="button"
          className="help-button"
          aria-expanded={isHelpOpen}
          onClick={() => setIsHelpOpen(!isHelpOpen)}
        >
          {messages.nav.help}
        </button>
      </header>
      {isHelpOpen && <HelpPanel country={account?.country ?? null} />}
      {failure !== undefined && (
        <div className="narrow">
          <ErrorNote>{errorText(messages, failure)}</ErrorNote>
          <button type="button" onClick={() => void loadAccount()}>
            {messages.chat.retry}
          </button>
        </div>
      )}
      {account === undefined && failure === undefined && (
        <p className="narrow">{messages.loading}</p>
      )}
      {page === 'privacy' && <Privacy onClose={() => setPage('chat')} />}
      {account === null && page !== 'privacy' && (
        <main className="narrow">
          <h1>{messages.tagline}</h1>
          <p>{messages.intro}</p>
          <Auth onSignedIn={() => void loadAccount()} onPrivacy={() => setPage('privacy')} />
          <ul>
            {messages.promises.map((promise) => (
              <li key={promise}>{promise}</li>
            ))}
          </ul>
          <p className="muted">{messages.notEmergency}</p>
        </main>
      )}
      {account && !account.onboarded && page !== 'privacy' && (
        <Welcome initial={account.default_style} onDone={loadAccount} />
      )}
      {account?.onboarded && page === 'chat' && <Chat account={account} />}
      {account?.onboarded && page === 'progress' && <Progress />}
      {account && page === 'memory' && <MemoryPage />}
      {account && page === 'settings' && (
        <Settings
          account={account}
          onChanged={loadAccount}
          onSignedOut={signedOut}
          onPrivacy={() => setPage('privacy')}
        />
      )}
    </LocaleContext>
  )
}
