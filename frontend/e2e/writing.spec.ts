import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

async function csrf(page: Page) {
  return (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
}

async function newProject(page: Page, title: string) {
  const r = await page.request.post('/api/v1/projects', { data: { title }, headers: { 'X-CSRFToken': await csrf(page) } })
  return (await r.json()) as { id: string }
}

async function typeInEditor(page: Page, text: string) {
  await page.locator('.ProseMirror').click()
  await page.keyboard.press('Control+End')
  await page.keyboard.type(text)
}

test.setTimeout(120_000)
test('MVP-B flow: project → discover → library → read → note → cite → document → export', async ({ page }) => {
  await signUp(page)
  const project = await newProject(page, 'Thesis chapter 2')
  await page.goto(`/app/projects/${project.id}`)
  await expect(page.getByTestId('project-selector')).toContainText('Thesis chapter 2')

  // Discover (local corpus) and save two papers into the project.
  await page.goto('/app/discover?source=local&q=retrieval')
  const results = page.getByTestId('results-list')
  await results.getByTestId('save-to-library').nth(0).click()
  await results.getByTestId('save-to-library').nth(1).click()
  await expect(results.getByTestId('in-library')).toHaveCount(2)

  // Library → attach a real PDF → read it.
  await results.getByTestId('in-library').first().click()
  const panel = page.getByTestId('item-panel')
  await panel.getByTestId('pdf-input').setInputFiles(PDFS + 'synthetic-text.pdf')
  await expect(panel.getByTestId('file-status')).toHaveText('Text ready', { timeout: 20_000 })
  await panel.getByTestId('open-reader').click()
  await expect(page).toHaveURL(/\/app\/read\/[0-9a-f-]{36}/)
  await expect(page.getByTestId('pdf-page')).toHaveCount(3)

  // Note on the project.
  await page.goto(`/app/projects/${project.id}?tab=notes`)
  await page.getByRole('button', { name: 'New note' }).click()
  await page.getByLabel(/Note/).last().fill('Dense retrieval beats BM25 on NQ; cite in 2.1.')
  await page.getByRole('button', { name: 'Add note' }).click()
  await expect(page.getByText('Dense retrieval beats BM25 on NQ')).toBeVisible()

  // Document in the project.
  await page.getByRole('tab', { name: 'Documents' }).click()
  await page.getByRole('button', { name: 'New document' }).click()
  await page.getByLabel('Document title').fill('Related work')
  await page.getByRole('button', { name: 'Create' }).click()
  await expect(page).toHaveURL(/\/app\/documents\/[0-9a-f-]{36}$/)
  const docUrl = page.url()

  await page.locator('.ProseMirror').click()
  await page.getByLabel('Text style').selectOption('2')
  await page.keyboard.type('Dense and sparse retrieval')
  await page.keyboard.press('Enter')
  await page.keyboard.type('Learned retrievers outperform lexical baselines ')
  await expect(page.getByRole('navigation', { name: 'Outline' })).toContainText('Dense and sparse retrieval')

  // Cite two sources in one citation, with a page for the first.
  await page.getByRole('button', { name: 'Insert citation' }).click()
  const dialog = page.getByRole('dialog')
  const boxes = dialog.getByRole('checkbox')
  await expect(boxes).toHaveCount(2)
  await boxes.nth(0).check()
  await boxes.nth(1).check()
  await dialog.getByRole('textbox', { name: /^Page for/ }).first().fill('4')
  await dialog.getByRole('button', { name: 'Insert', exact: true }).click()
  const cite = page.locator('.citation-node button')
  await expect(cite).toHaveText(/^\(.+, \d{4}.*p\. 4.*\)$/)
  await typeInEditor(page, '.')
  await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()
  const refs = page.getByRole('region', { name: 'References' }).locator('li')
  await expect(refs).toHaveCount(2)

  // IEEE switches labels and numbering.
  await page.getByLabel('Citation style').selectOption('ieee')
  await expect(cite).toHaveText(/^\[1\], \[2\]|^\[1, p\. 4\], \[2\]|^\[\d.*\]$/)
  await expect(refs.first()).toHaveText(/^\[1\] /)

  // Reload: everything persisted.
  await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()
  await page.reload()
  await expect(page.locator('.ProseMirror h2')).toHaveText('Dense and sparse retrieval')
  await expect(page.getByLabel('Citation style')).toHaveValue('ieee')
  await expect(page.locator('.citation-node button')).toHaveText(/^\[/)
  await expect(page.getByRole('complementary', { name: 'Sources' })).toContainText('cited 1×')

  // Export: Markdown contains the text, the in-text citation and the reference list.
  const id = docUrl.split('/').pop()!
  const md = await page.request.get(`/api/v1/documents/${id}/export?format=markdown&style=apa`)
  expect(md.status()).toBe(200)
  const text = await md.text()
  expect(text).toContain('### Dense and sparse retrieval') // the title is the only level-1 heading
  expect(text).toMatch(/Learned retrievers outperform lexical baselines \(.+p\. 4.*\)\./)
  expect(text).toContain('## References')

  // Versions: save one, change text, restore it.
  await page.getByRole('button', { name: 'Versions' }).click()
  await page.getByLabel('Name this version (optional)').fill('Before edits')
  await page.getByRole('button', { name: 'Save version' }).click()
  await expect(page.getByRole('dialog').getByText('Before edits')).toBeVisible()
  await page.keyboard.press('Escape')
  await typeInEditor(page, ' Extra sentence to undo.')
  await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()
  await page.getByRole('button', { name: 'Versions' }).click()
  await page.getByRole('dialog').getByRole('listitem').filter({ hasText: 'Before edits' }).getByRole('button', { name: 'View' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Restore' }).click()
  await page.getByRole('alertdialog').getByRole('button', { name: 'Restore' }).click()
  await expect(page.locator('.ProseMirror')).not.toContainText('Extra sentence')

  // Accessibility of the editor page.
  const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(axe.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([])
})

test('two tabs editing the same document: conflict is shown, keep mine wins, theirs is kept as a version', async ({ browser }) => {
  const ctx = await browser.newContext()
  const a = await ctx.newPage()
  await signUp(a)
  const project = await newProject(a, 'Conflicts')
  const r = await a.request.post(`/api/v1/projects/${project.id}/documents`, { data: { title: 'Shared draft' }, headers: { 'X-CSRFToken': await csrf(a) } })
  const doc = (await r.json()) as { id: string }
  const b = await ctx.newPage()
  await a.goto(`/app/documents/${doc.id}`)
  await b.goto(`/app/documents/${doc.id}`)
  await expect(b.locator('.ProseMirror')).toBeVisible()

  await typeInEditor(a, 'Text from tab A.')
  await expect(a.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()
  await typeInEditor(b, 'Text from tab B.')
  await expect(b.getByRole('alert')).toContainText('changed in another tab')
  await b.getByRole('button', { name: 'Keep my version' }).click()
  await expect(b.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()

  await a.reload()
  await expect(a.locator('.ProseMirror')).toContainText('Text from tab B.')
  await a.getByRole('button', { name: 'Versions' }).click()
  await expect(a.getByRole('dialog')).toContainText('Replaced in a conflict')
  await ctx.close()
})
