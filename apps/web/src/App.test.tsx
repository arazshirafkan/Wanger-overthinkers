import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App.tsx'
import { pickLocale } from './i18n.ts'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('signed out: Persian is right-to-left and help needs no working API', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (url) => {
      const status = String(url) === '/api/account' ? 401 : 503
      return new Response(null, { status })
    }),
  )
  render(<App />)
  await userEvent.selectOptions(await screen.findByLabelText('Language'), 'fa')
  expect(document.documentElement.dir).toBe('rtl')
  await userEvent.click(screen.getByRole('button', { name: 'کمک فوری' }))
  expect(screen.getByRole('link', { name: 'findahelpline.com' })).toBeDefined()
})

test.each([
  [['fa-IR', 'en'], 'fa'],
  [['de', 'fa'], 'fa'],
  [['de'], 'en'],
  [['constructor'], 'en'],
])('preferred languages %j select %s', (preferred, expected) => {
  expect(pickLocale(preferred)).toBe(expected)
})
