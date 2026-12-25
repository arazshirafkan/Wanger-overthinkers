import { useContext, useEffect, useId, useState, type ReactNode } from 'react'
import { api, type Resource } from './api.ts'
import { countryName } from './helpers.ts'
import { LocaleContext, isLocale, locales, useMessages, type Locale } from './i18n.ts'

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="error">
      {children}
    </p>
  )
}

export function Field(props: {
  label: string
  value: string
  onChange: (value: string) => void
  hint?: string
  type?: string
  autoComplete?: string
  dir?: 'ltr'
  required?: boolean
  min?: number
  max?: number
}) {
  const id = useId()
  const { label, hint, onChange, required = true, ...input } = props
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        {...input}
        id={id}
        required={required}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(event) => onChange(event.target.value)}
      />
      {hint && (
        <small id={`${id}-hint`} className="muted">
          {hint}
        </small>
      )}
    </div>
  )
}

export function Check(props: {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  required?: boolean
}) {
  return (
    <label className="check">
      <input
        type="checkbox"
        checked={props.checked}
        required={props.required}
        onChange={(event) => props.onChange(event.target.checked)}
      />
      {props.label}
    </label>
  )
}

export function LocaleSelect({ onChange }: { onChange: (locale: Locale) => void }) {
  const messages = useMessages()
  const locale = useContext(LocaleContext)
  return (
    <label className="inline">
      {messages.language}
      <select
        value={locale}
        onChange={(event) => {
          if (isLocale(event.target.value)) onChange(event.target.value)
        }}
      >
        {Object.entries(locales).map(([code, { name }]) => (
          <option key={code} value={code} lang={code}>
            {name}
          </option>
        ))}
      </select>
    </label>
  )
}

export function ResourceList({ resources }: { resources: Resource[] }) {
  return (
    <ul className="resources">
      {resources.map(({ name, contact }) => (
        <li key={contact}>
          {contact.startsWith('https://') ? (
            <a href={contact} target="_blank" rel="noreferrer">
              {name}
            </a>
          ) : (
            <>
              {name}:{' '}
              <a href={`tel:${contact}`} dir="ltr">
                {contact}
              </a>
            </>
          )}
        </li>
      ))}
    </ul>
  )
}

/** Help lines. Works signed out, and falls back to a link when the API is unreachable. */
export function HelpPanel({ country: initial }: { country: string | null }) {
  const messages = useMessages()
  const locale = useContext(LocaleContext)
  const [countries, setCountries] = useState<string[]>([])
  const [country, setCountry] = useState(initial ?? '')
  const [resources, setResources] = useState<Resource[]>([
    { name: 'findahelpline.com', contact: 'https://findahelpline.com' },
  ])

  useEffect(() => {
    api<string[]>('GET', '/countries').then(setCountries, () => {})
  }, [])
  useEffect(() => {
    let isCurrent = true
    api<Resource[]>('GET', `/resources?locale=${locale}&country=${country}`).then(
      (result) => isCurrent && setResources(result),
      () => {},
    )
    return () => {
      isCurrent = false
    }
  }, [locale, country])

  return (
    <section className="help" aria-label={messages.help.title}>
      <h2>{messages.help.title}</h2>
      <p>{messages.help.text}</p>
      <label className="inline">
        {messages.help.country}
        <select value={country} onChange={(event) => setCountry(event.target.value)}>
          <option value="">{messages.help.anyCountry}</option>
          {countries.map((code) => (
            <option key={code} value={code}>
              {countryName(locale, code)}
            </option>
          ))}
        </select>
      </label>
      <ResourceList resources={resources} />
    </section>
  )
}
