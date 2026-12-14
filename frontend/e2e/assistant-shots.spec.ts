import { test, expect } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

// Not a regression test: review screenshots for Phase 6 when SHOTS=1.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
const dir = process.env.SHOTS_DIR ?? 'latest'
const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 390]) {
    test(`${theme} ${w}`, async ({ page }) => {
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      await signUp(page)
      const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
      const h = { 'X-CSRFToken': csrf }
      const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Citation recommendation for thesis' }, headers: h })).json()
      const found = await (await page.request.get('/api/v1/papers/search?source=local&q=graph%20retrieval&per_page=10')).json()
      const saved = await (await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: found.results.slice(0, 3).map((p: { id: string }) => p.id), project_id: project.id }, headers: h })).json()
      await page.request.post(`/api/v1/library/items/${saved.item_ids[0]}/files`, { multipart: { file: { name: 'synthetic-text.pdf', mimeType: 'application/pdf', buffer: Buffer.from(await (await import('node:fs/promises')).readFile(PDFS + 'synthetic-text.pdf')) } }, headers: h })
      await expect.poll(async () => (await (await page.request.get(`/api/v1/library/items/${saved.item_ids[0]}/files`)).json())[0].status, { timeout: 20_000 }).toBe('ready')
      const shot = async (name: string) => { await page.waitForLoadState('networkidle'); await page.waitForTimeout(300); await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` }) }
      await page.goto('/app/assistant?q=graph%20propagation%20recall')
      await expect(page.getByTestId('passages')).toBeVisible()
      await shot('assistant')
      await page.goto(`/app/projects/${project.id}?tab=related`)
      await page.getByTestId('run-recommendations').click()
      await expect(page.getByTestId('rec-list')).toBeVisible()
      await shot('project-related')
      await page.goto(`/app/library?item=${saved.item_ids[0]}`)
      await page.getByTestId('item-panel').getByTestId('run-recommendations').click()
      await expect(page.getByTestId('item-panel').getByTestId('rec-list')).toBeVisible()
      await page.getByTestId('item-panel').getByTestId('rec-list').scrollIntoViewIfNeeded()
      await shot('library-related')
    })
  }
}
