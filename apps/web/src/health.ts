export type ServiceStatus = 'ok' | 'unavailable'

export async function fetchServiceStatus(): Promise<ServiceStatus> {
  try {
    const response = await fetch('/health/ready', { signal: AbortSignal.timeout(5000) })
    if (!response.ok) return 'unavailable'
    // A misrouted request can return an HTML page with status 200, so check the body too.
    const body: unknown = await response.json()
    const isOk =
      typeof body === 'object' && body !== null && 'status' in body && body.status === 'ok'
    return isOk ? 'ok' : 'unavailable'
  } catch {
    return 'unavailable'
  }
}
