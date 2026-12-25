import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App.tsx'
import { pickLocale } from './i18n.ts'

function stubFetch(...responses: Response[]) {
  const fetchStub = vi.fn<typeof fetch>()
  for (const response of responses) fetchStub.mockResolvedValueOnce(response)
  vi.stubGlobal('fetch', fetchStub)
}

const healthy = () => Response.json({ status: 'ok' })
const unhealthy = () => Response.json({ status: 'unavailable' }, { status: 503 })

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('switching to Persian translates the page and makes it right-to-left', async () => {
  stubFetch(healthy())
  render(<App />)
  await screen.findByText('Available')

  await userEvent.selectOptions(screen.getByLabelText('Language'), 'fa')

  expect(screen.getByText('در دسترس')).toBeDefined()
  expect(document.documentElement.lang).toBe('fa')
  expect(document.documentElement.dir).toBe('rtl')
})

test('an unavailable service can be checked again', async () => {
  stubFetch(unhealthy(), healthy())
  render(<App />)

  await userEvent.click(await screen.findByRole('button', { name: 'Check again' }))

  expect(await screen.findByText('Available')).toBeDefined()
})

test('an HTML page returned with status 200 does not count as healthy', async () => {
  stubFetch(new Response('<!doctype html>'))
  render(<App />)
  expect(await screen.findByText('Unavailable')).toBeDefined()
})

test.each([
  [['fa-IR', 'en'], 'fa'],
  [['de', 'fa'], 'fa'],
  [['de'], 'en'],
  [['constructor'], 'en'],
])('preferred languages %j select %s', (preferred, expected) => {
  expect(pickLocale(preferred)).toBe(expected)
})
