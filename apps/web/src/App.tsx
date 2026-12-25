import { useEffect, useState } from 'react'
import { fetchServiceStatus, type ServiceStatus } from './health.ts'
import { isLocale, locales, pickLocale } from './i18n.ts'

export function App() {
  const [locale, setLocale] = useState(() => pickLocale(navigator.languages))
  const [status, setStatus] = useState<ServiceStatus | 'checking'>('checking')
  const { dir, messages } = locales[locale]

  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = dir
  }, [locale, dir])

  useEffect(() => {
    if (status !== 'checking') return
    let isCurrent = true
    void fetchServiceStatus().then((result) => {
      if (isCurrent) setStatus(result)
    })
    return () => {
      isCurrent = false
    }
  }, [status])

  return (
    <div className="page">
      <header>
        <span className="brand" dir="ltr">
          Wanger Overthinkers
        </span>
        <label>
          {messages.language}
          <select
            value={locale}
            onChange={(event) => {
              if (isLocale(event.target.value)) setLocale(event.target.value)
            }}
          >
            {Object.entries(locales).map(([code, { name }]) => (
              <option key={code} value={code} lang={code}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </header>

      <main>
        <h1>{messages.tagline}</h1>
        <p className="intro">{messages.intro}</p>
        <p className="notice">{messages.earlyStage}</p>

        <h2>{messages.promisesTitle}</h2>
        <ul>
          {messages.promises.map((promise) => (
            <li key={promise}>{promise}</li>
          ))}
        </ul>
      </main>

      <footer>
        <div className="service">
          <span>{messages.serviceStatus}:</span>
          <strong role="status" className={status}>
            {messages.status[status]}
          </strong>
          {status === 'unavailable' && (
            <button type="button" onClick={() => setStatus('checking')}>
              {messages.retry}
            </button>
          )}
        </div>
        <p>{messages.notEmergency}</p>
      </footer>
    </div>
  )
}
