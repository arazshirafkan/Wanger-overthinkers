import { expect, test, type Page } from '@playwright/test'

const password = 'correct horse battery'

async function signUp(page: Page): Promise<string> {
  const username = `user-${crypto.randomUUID().slice(0, 8)}`
  await page.goto('/')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('I am 18 or older.').check()
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByRole('button', { name: 'I have saved it' }).click()
  await page.getByRole('button', { name: 'Skip' }).click()
  await expect(page.getByRole('heading', { name: 'What is on your mind?' })).toBeVisible()
  return username
}

async function say(page: Page, text: string) {
  await page.getByRole('textbox', { name: 'Write a message…' }).fill(text)
  await page.keyboard.press('Enter')
}

test('chat, remember with consent, withdraw, and delete everything', async ({ page }) => {
  const problems: string[] = []
  page.on('pageerror', (error) => problems.push(error.message))
  page.on('console', (message) => {
    // Includes Content-Security-Policy violations. 401 is the normal signed-out answer.
    if (message.type() === 'error' && !message.text().includes('401')) problems.push(message.text())
  })
  const username = await signUp(page)

  await say(page, 'My asthma worries me')
  await expect(page.getByText("Let's slow this down").first()).toBeVisible()
  await page.getByRole('button', { name: 'Remember this' }).click()
  await page.getByLabel('Is this sensitive?').selectOption('Health')
  await page.getByLabel('I agree that memories').check()
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByLabel('Is this sensitive?')).toBeHidden()

  await page.getByRole('button', { name: 'Memory' }).click()
  await expect(page.getByText('Active · Health')).toBeVisible()
  await page.getByLabel('Health').click()
  await expect(page.getByText('Not used: consent withdrawn · Health')).toBeVisible()

  await page.reload()
  await page.getByRole('button', { name: /^My asthma/ }).click()
  await expect(page.getByText("Let's slow this down").first()).toBeVisible()

  await page.getByRole('button', { name: 'Settings' }).click()
  await page.getByLabel('Your password').fill(password)
  page.once('dialog', (dialog) => void dialog.accept())
  await page.getByRole('button', { name: 'Delete account forever' }).click()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('Wrong username or password.')
  expect(problems).toEqual([])
})

test('a crisis message shows help lines for the chosen country', async ({ page }) => {
  await signUp(page)
  await page.getByRole('button', { name: 'Settings' }).click()
  await page.getByLabel('Country, for help lines').selectOption('GB')
  await page.getByRole('button', { name: 'Chat' }).click()
  await page.getByRole('button', { name: 'I am not okay' }).click()
  await expect(page.getByRole('link', { name: '999' })).toBeVisible()
  await say(page, 'I want to die')
  await expect(page.getByRole('link', { name: '116123' })).toBeVisible()
  await expect(page.getByText('nobody is monitoring this chat').first()).toBeVisible()
})

test('Persian on a phone: right-to-left and no sideways scrolling', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 })
  await signUp(page)
  await page.getByRole('button', { name: 'Settings' }).click()
  await page.getByLabel('Language').selectOption('fa')
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  for (const name of ['گفت‌وگو', 'هدف‌ها', 'حافظه', 'تنظیمات']) {
    await page.getByRole('button', { name, exact: true }).click()
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow, name).toBe(0)
  }
})

test('goals, an exercise, and a check-in that survives a reload', async ({ page }) => {
  await signUp(page)
  await page.getByRole('button', { name: 'Goals' }).click()
  await page.getByLabel('Goal', { exact: true }).fill('Sleep earlier')
  await page.getByRole('button', { name: 'Add goal' }).click()
  await page.getByRole('button', { name: 'Mark as done' }).click()
  await expect(page.getByText('Done', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Sort a worry' }).click()
  await page.getByLabel('Tension before').fill('8')
  await page.getByLabel('What worries you?').fill('The exam')
  await page.getByLabel('Tension after').fill('5')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('8 → 5')).toBeVisible()

  await page.getByRole('button', { name: 'Settings' }).click()
  await page.getByLabel('Send me check-ins').check()
  await page.getByLabel('Not before (hour)').fill('0')
  await page.getByLabel('Not after (hour)').fill('24')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('Saved.')).toBeVisible()
  for (const _ of [1, 2]) {
    await page.reload()
    await expect(page.getByText('Checking in, as you asked').first()).toBeVisible()
  }
})

test('sign-up explains privacy and sets help lines for the country', async ({ browser }) => {
  const context = await browser.newContext({ timezoneId: 'Asia/Tehran', locale: 'en-US' })
  const page = await context.newPage()
  await page.goto('/')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByLabel('Country, for help lines')).toHaveValue('IR')
  await page.getByRole('button', { name: 'Privacy' }).click()
  await expect(page.getByText('has not been reviewed by a lawyer')).toBeVisible()
  await context.close()
})
