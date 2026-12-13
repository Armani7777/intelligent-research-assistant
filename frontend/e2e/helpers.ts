import type { Page } from '@playwright/test'

export const PASSWORD = 'correct-horse-battery-9'

export function uniqueEmail(tag = 'user'): string {
  return `${tag}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.org`
}

/** Register through the real API using the page's cookie jar, so the page is signed in afterwards. */
export async function signUp(page: Page, email = uniqueEmail()): Promise<string> {
  await page.request.get('/api/v1/auth/csrf')
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const r = await page.request.post('/api/v1/auth/register', { data: { email, password: PASSWORD, display_name: 'E2E' }, headers: { 'X-CSRFToken': csrf } })
  if (r.status() !== 201) throw new Error(`register failed: ${r.status()} ${await r.text()}`)
  return email
}
