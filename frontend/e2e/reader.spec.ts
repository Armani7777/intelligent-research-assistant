import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { fileURLToPath } from 'node:url'
import { signUp, uniqueEmail } from './helpers.ts'

const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

/** Save the first local search result and open its library side panel. Returns the panel locator. */
async function savedItemPanel(page: Page) {
  await page.goto('/app/discover?source=local&q=retrieval')
  await page.getByTestId('results-list').getByTestId('save-to-library').first().click()
  await page.getByTestId('in-library').first().click()
  await expect(page).toHaveURL(/item=[0-9a-f-]{36}/)
  return page.getByTestId('item-panel')
}

async function attach(page: Page, name: string) {
  const panel = page.getByTestId('item-panel')
  await panel.getByTestId('pdf-input').setInputFiles(PDFS + name)
}

async function selectTextOnPage(page: Page, pageNo: number, needle: string) {
  await page.evaluate(({ pageNo, needle }) => {
    const layer = document.querySelector(`[data-page="${pageNo}"] .textLayer`)!
    const span = [...layer.querySelectorAll('span')].find((s) => (s.textContent ?? '').includes(needle))!
    const node = span.firstChild!
    const i = node.textContent!.indexOf(needle)
    const r = document.createRange()
    r.setStart(node, i)
    r.setEnd(node, i + needle.length)
    const sel = window.getSelection()!
    sel.removeAllRanges()
    sel.addRange(r)
  }, { pageNo, needle })
  await page.locator(`[data-page="${pageNo}"]`).dispatchEvent('pointerup')
}

test('upload a real PDF → parsed by the worker → read, find, highlight, comment → reopen', async ({ page }) => {
  await signUp(page)
  const panel = await savedItemPanel(page)
  await attach(page, 'synthetic-text.pdf')
  await expect(panel.getByTestId('file-status')).toHaveText('Text ready', { timeout: 20_000 }) // real Celery worker
  await expect(panel.getByText('3 pages')).toBeVisible()
  await panel.getByTestId('open-reader').click()
  await expect(page).toHaveURL(/\/app\/read\/[0-9a-f-]{36}/)
  const readerUrl = page.url().split('?')[0]!

  await expect(page.getByTestId('page-total')).toHaveText('/ 3')
  await expect(page.getByTestId('pdf-page')).toHaveCount(3)
  await expect(page.locator('[data-page="1"] .textLayer span').first()).toBeAttached()
  // The canvas really drew something (not a blank placeholder).
  const inked = await page.evaluate(() => {
    const c = document.querySelector<HTMLCanvasElement>('[data-page="1"] canvas')!
    const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data
    let dark = 0
    for (let i = 0; i < d.length; i += 4) if (d[i]! < 128) dark++
    return dark
  })
  expect(inked).toBeGreaterThan(500)

  // Zoom
  await page.getByRole('button', { name: 'Zoom in' }).click()
  await expect(page.getByTestId('zoom')).toHaveText('150%')

  // Find over extracted text
  await page.getByTestId('find-input').fill('must-cite recall')
  await page.getByTestId('find-input').press('Enter')
  await expect(page.getByTestId('search-count')).toHaveText('6 text passages contain this')

  // Highlight on page 2 with a comment
  await page.getByTestId('page-input').fill('2')
  await page.getByTestId('page-input').press('Enter')
  await expect(page.locator('[data-page="2"] .textLayer span').first()).toBeAttached()
  await selectTextOnPage(page, 2, 'citation-graph propagation')
  await expect(page.getByTestId('add-highlight')).toBeEnabled()
  await page.getByTestId('add-highlight').click()
  await expect(page.getByTestId('highlight-card')).toHaveCount(1)
  await expect(page.getByTestId('highlight-card')).toContainText('citation-graph propagation')
  await expect(page.getByTestId('highlight-card')).toContainText('Page 2')
  await page.getByTestId('highlight-comment').fill('Core idea of the method.')
  await page.getByTestId('highlight-comment').blur()
  await page.getByRole('button', { name: 'Colour: green' }).click()
  await expect(page.getByRole('button', { name: 'Colour: green' })).toHaveAttribute('aria-pressed', 'true')
  await new AxeBuilder({ page }).analyze().then((r) => expect(r.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => v.id)).toEqual([]))

  // Reopen: highlight, comment and colour persist; the highlight is drawn on page 2.
  await page.goto(readerUrl)
  await expect(page.getByTestId('highlight-card')).toContainText('citation-graph propagation')
  await expect(page.getByTestId('highlight-comment')).toHaveValue('Core idea of the method.')
  await page.getByTestId('highlight-card').getByRole('button').first().click()
  await expect(page.locator('[data-page="2"] [data-testid="hl-rect"]').first()).toBeAttached()
})

test('scanned PDF is reported honestly, bad upload is rejected', async ({ page }) => {
  await signUp(page)
  const panel = await savedItemPanel(page)
  await attach(page, 'not-a-pdf.pdf')
  await expect(panel.getByTestId('upload-error')).toHaveText('This file is not a PDF.')
  await attach(page, 'synthetic-scan.pdf')
  await expect(panel.getByTestId('file-status')).toHaveText('No text layer', { timeout: 20_000 })
  await expect(panel.getByText(/OCR is not available/)).toBeVisible()
  await panel.getByTestId('open-reader').click()
  await expect(page.getByTestId('parse-banner')).toContainText('OCR is not available')
  await expect(page.getByTestId('pdf-page')).toHaveCount(2) // still readable
  await expect(page.getByTestId('find-input')).toBeDisabled()
})

test("another user cannot open or download someone else's PDF", async ({ page, browser }) => {
  await signUp(page)
  const panel = await savedItemPanel(page)
  await attach(page, 'synthetic-text.pdf')
  await expect(panel.getByTestId('file-status')).toHaveText('Text ready', { timeout: 20_000 })
  await panel.getByTestId('open-reader').click()
  await expect(page.getByTestId('pdf-page')).toHaveCount(3)
  const url = new URL(page.url())
  const fileId = url.pathname.split('/').pop()!
  const other = await browser.newPage({ baseURL: url.origin })
  await signUp(other, uniqueEmail('intruder'))
  await other.goto(url.pathname)
  await expect(other.getByText('PDF not found')).toBeVisible()
  const r = await other.request.get(`/api/v1/files/${fileId}/content`)
  expect(r.status()).toBe(404)
  await other.close()
})
