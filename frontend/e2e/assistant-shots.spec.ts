import { test, expect } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

// Not a regression test: assistant screenshots when SHOTS=1. Answers come from the local test stand-in, not Claude.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
const dir = process.env.SHOTS_DIR ?? 'latest'
const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 390]) {
    test(`${theme} ${w}`, async ({ page }) => {
      test.setTimeout(90_000)
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      await signUp(page)
      const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
      const found = await (await page.request.get('/api/v1/papers/search?source=local&q=retrieval&per_page=10')).json()
      const saved = await (await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: [found.results[0].id] }, headers: { 'X-CSRFToken': csrf } })).json()
      const { readFile } = await import('node:fs/promises')
      await page.request.post(`/api/v1/library/items/${saved.item_ids[0]}/files`, { multipart: { file: { name: 'synthetic-text.pdf', mimeType: 'application/pdf', buffer: await readFile(PDFS + 'synthetic-text.pdf') } }, headers: { 'X-CSRFToken': csrf } })
      await expect.poll(async () => (await (await page.request.get(`/api/v1/library/items/${saved.item_ids[0]}/files`)).json())[0].status, { timeout: 20_000 }).toBe('ready')
      const shot = async (name: string) => { await page.waitForLoadState('networkidle'); await page.waitForTimeout(400); await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` }) }
      await page.goto('/app/assistant')
      await expect(page.getByTestId('consent')).toBeVisible()
      await shot('assistant-consent')
      await page.getByTestId('consent-accept').click()
      await page.getByTestId('question').fill('How are hybrid retrieval lexical scores combined?')
      await page.getByTestId('ask-submit').click()
      const msg = page.getByTestId('messages').getByRole('listitem').first()
      await msg.getByTestId('source-chip').first().click()
      await expect(msg.getByTestId('source-detail')).toBeVisible()
      await shot('assistant-answer')
    })
  }
}
