import { useState, type FormEvent } from 'react'
import { ApiError } from './api.ts'
import { useMessages, type Messages } from './i18n.ts'

export function errorText(messages: Messages, error: unknown): string {
  if (error instanceof ApiError && error.status === 0) return messages.errors.network
  if (error instanceof ApiError && error.status === 429) return messages.errors.tooMany
  return messages.errors.unknown
}

/** Runs an action, tracking whether it is busy and what went wrong. */
export function useAction(explain?: (status: number) => string | undefined) {
  const messages = useMessages()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(undefined)
    try {
      await action()
    } catch (reason) {
      const known = reason instanceof ApiError ? explain?.(reason.status) : undefined
      setError(known ?? errorText(messages, reason))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run }
}

export function onSubmit(action: () => void) {
  return (event: FormEvent) => {
    event.preventDefault()
    action()
  }
}

export function countryName(locale: string, code: string): string {
  return new Intl.DisplayNames([locale], { type: 'region' }).of(code) ?? code
}
