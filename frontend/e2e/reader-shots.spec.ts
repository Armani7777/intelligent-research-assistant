import { test, expect, type Page } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

// Not a regression test: review screenshots of the real reader when SHOTS=1 (into docs/screenshots/$SHOTS_DIR).
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
const dir = process.env.SHOTS_DIR ?? 'latest'
const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

async function seed(page: Page) {
  await signUp(page)
  await page.goto('/app/discover?source=local&q=retrieval')
  await page.getByTestId('results-list').getByTestId('save-to-library').first().click()
  await page.getByTestId('in-library').first().click()
  const panel = page.getByTestId('item-panel')
  await panel.getByTestId('pdf-input').setInputFiles(PDFS + 'synthetic-scan.pdf')
  await expect(panel.getByTestId('file-status').first()).toHaveText('No text layer', { timeout: 20_000 })
  await panel.getByTestId('pdf-input').setInputFiles(PDFS + 'synthetic-text.pdf')
  await expect(panel.getByTestId('file-status').nth(1)).toHaveText('Text ready', { timeout: 20_000 })
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const itemId = new URL(page.url()).searchParams.get('item')!
  const files = await (await page.request.get(`/api/v1/library/items/${itemId}/files`)).json()
  const text = files.find((f: { filename: string }) => f.filename === 'synthetic-text.pdf')
  const scan = files.find((f: { filename: string }) => f.filename === 'synthetic-scan.pdf')
  // Highlights are made through the real text selection, so their rectangles are what a user would get.
  await page.goto(`/app/read/${text.id}`)
  for (const [needle, color, comment] of [
    ['Graph propagation for citation recommendation', 'yellow', 'Problem statement.'],
    ['citation-graph propagation', 'green', 'Core idea of the method; compare with chapter 3.'],
    ['Hybrid retrieval fuses lexical and dense scores', 'blue', ''],
  ] as const) {
    await expect(page.locator('[data-page="1"] .textLayer span').first()).toBeAttached()
    await page.evaluate((needle) => {
      const span = [...document.querySelectorAll('[data-page="1"] .textLayer span')].find((s) => (s.textContent ?? '').includes(needle))!
      const node = span.firstChild!
      const i = node.textContent!.indexOf(needle)
      const r = document.createRange()
      r.setStart(node, i)
      r.setEnd(node, i + needle.length)
      window.getSelection()!.removeAllRanges()
      window.getSelection()!.addRange(r)
    }, needle)
    await page.locator('[data-page="1"]').dispatchEvent('pointerup')
    await page.getByTestId('add-highlight').click()
    const res = await page.request.get(`/api/v1/files/${text.id}/highlights`)
    const hs = await res.json()
    const h = hs.find((x: { quote: string }) => x.quote === needle)
    await page.request.patch(`/api/v1/highlights/${h.id}`, { data: { color, comment }, headers: { 'X-CSRFToken': csrf } })
  }
  return { itemId, text: text.id, scan: scan.id }
}

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 1024, 390]) {
    test(`${theme} ${w}`, async ({ page }) => {
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      const s = await seed(page)
      const shot = async (name: string) => {
        await page.waitForLoadState('networkidle')
        await page.waitForTimeout(600)
        await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` })
      }
      await page.goto(`/app/library?item=${s.itemId}`)
      await shot('library-item-files')
      await page.goto(`/app/read/${s.text}`)
      await expect(page.getByTestId('pdf-page')).toHaveCount(3)
      await shot('reader')
      await page.getByTestId('find-input').fill('must-cite')
      await page.getByTestId('find-input').press('Enter')
      await shot('reader-find')
      await page.goto(`/app/read/${s.scan}`)
      await expect(page.getByTestId('parse-banner')).toBeVisible()
      await shot('reader-scan')
    })
  }
}
