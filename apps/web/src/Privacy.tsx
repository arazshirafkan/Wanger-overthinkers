import { useEffect, useState } from 'react'
import { api, type ServiceInfo } from './api.ts'
import { useMessages } from './i18n.ts'

export function Privacy({ onClose }: { onClose: () => void }) {
  const messages = useMessages()
  const text = messages.privacy
  const [service, setService] = useState<ServiceInfo>()

  useEffect(() => {
    api<ServiceInfo>('GET', '/service').then(setService, () => {})
  }, [])

  return (
    <main className="narrow">
      <h1>{text.title}</h1>
      {service && !service.is_reviewed && <p className="notice">{text.draft}</p>}
      {text.sections.map(({ title, body }) => (
        <section key={title}>
          <h2>{title}</h2>
          <p>{body}</p>
        </section>
      ))}
      {service && (
        <>
          <h2>{text.ai}</h2>
          <p>
            {!service.ai.is_language_model
              ? text.aiDemo
              : service.ai.is_self_hosted
                ? text.aiOwn
                : text.aiExternal}
          </p>
          <h2>{text.contact}</h2>
          <p>
            <bdi>{service.operator_contact ?? text.noContact}</bdi>
          </p>
        </>
      )}
      <button type="button" onClick={onClose}>
        {text.back}
      </button>
    </main>
  )
}
