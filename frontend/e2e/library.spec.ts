import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'
import { signUp, uniqueEmail } from './helpers.ts'

async function noSeriousA11yIssues(page: import('@playwright/test').Page) {
  const r = await new AxeBuilder({ page }).analyze()
  const bad = r.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')
  expect(bad.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([])
}

const BIB = `@article{karp, title = {A Paper From My Old Library}, author = {Doe, Jane and Roe, Rick}, year = {2019}, journal = {Journal of Tests}}
@misc{dup, title = {A paper from my old library}, year = {2019}}
@misc{broken, author = {Nobody}}
`

test('find → save to project → organise → note → export → reload', async ({ page }) => {
  await signUp(page)
  // A project to save into, selected as the working context.
  await page.goto('/app/projects')
  await page.getByRole('button', { name: 'New project' }).first().click()
  await page.getByLabel('Title').fill('E2E survey')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page).toHaveURL(/\/app\/projects\/[0-9a-f-]{36}/)
  const projectUrl = page.url()
  await expect(page.getByRole('heading', { name: 'E2E survey' })).toBeVisible() // opening it makes it the working context
  await expect(page.getByTestId('project-selector')).toHaveValue(projectUrl.split('/').pop()!)

  // Find two papers in the local corpus and save them (one individually, then bulk).
  await page.goto('/app/discover?source=local&q=retrieval')
  const list = page.getByTestId('results-list')
  await expect(list.getByRole('listitem').first()).toBeVisible()
  const firstTitle = (await list.getByRole('listitem').nth(0).getByRole('link').first().innerText()).trim()
  await list.getByRole('listitem').nth(0).getByTestId('save-to-library').click()
  await expect(list.getByRole('listitem').nth(0).getByTestId('in-library')).toBeVisible()
  await list.getByRole('listitem').nth(1).getByRole('checkbox').check()
  await list.getByRole('listitem').nth(2).getByRole('checkbox').check()
  await page.getByTestId('bulk-save').click()
  await expect(page.getByText(/2 saved \(2 new\)/)).toBeVisible()
  await expect(list.getByTestId('in-library')).toHaveCount(3)

  // Library: three items; create a collection, file two items, tag and set status.
  await page.goto('/app/library')
  await expect(page.getByTestId('library-count')).toHaveText('3 papers')
  await page.getByTestId('new-collection').click()
  await page.getByTestId('new-collection-name').fill('Core reading')
  await page.getByRole('button', { name: 'Add', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Core reading' })).toBeVisible()
  await expect(page.getByTestId('library-empty')).toBeVisible()
  await page.getByRole('button', { name: /All items/ }).click()
  await page.getByRole('checkbox', { name: 'Select all' }).check()
  await page.getByTestId('bulk-collection').selectOption({ label: 'Core reading' })
  await expect(page.getByText('Updated 3 papers')).toBeVisible()
  await page.getByTestId('bulk-status').selectOption('reading')
  await expect(page.getByTestId('library-table').getByText('Reading')).toHaveCount(3)

  // Open one item: tag it, write a note.
  await page.getByTestId('library-table').getByRole('button', { name: firstTitle }).click()
  const panel = page.getByTestId('item-panel')
  await expect(panel.getByRole('heading', { name: firstTitle })).toBeVisible()
  await panel.getByTestId('tag-input').fill('baseline, dense')
  await panel.getByRole('button', { name: 'Add tag' }).click()
  await expect(panel.getByText('baseline')).toBeVisible()
  await panel.getByTestId('item-status').selectOption('read')
  await panel.getByTestId('add-note').click()
  await panel.getByTestId('note-body').fill('Strong baseline; compare with hybrid retrieval.')
  await panel.getByTestId('note-save').click()
  await expect(panel.getByTestId('note-card')).toContainText('Strong baseline')

  // Reload: everything persisted, the open item comes back from the URL.
  await page.reload()
  await expect(page.getByTestId('item-panel').getByTestId('note-card')).toContainText('Strong baseline')
  await noSeriousA11yIssues(page)
  await expect(page.getByRole('button', { name: /baseline 1/ })).toBeVisible()
  await page.getByRole('button', { name: /baseline 1/ }).click()
  await expect(page.getByTestId('library-count')).toHaveText('1 papers')

  // Export BibTeX of the whole library and check the file.
  await page.getByRole('button', { name: /All items/ }).click()
  const [download] = await Promise.all([page.waitForEvent('download'), page.getByTestId('export-bibtex').click()])
  expect(download.suggestedFilename()).toBe('library.bib')
  const bib = await readFile((await download.path())!, 'utf8')
  expect(bib.match(/^@/gm)?.length).toBe(3)
  expect(bib).toContain('archiveprefix = {arXiv}')

  // Papers were saved while the project was the working context, so the project lists them; Notes lists the note.
  await page.goto(projectUrl + '?tab=sources')
  await expect(page.getByTestId('project-source-count')).toHaveText('3 papers in this project')
  await expect(page.getByTestId('project-sources')).toContainText(firstTitle)
  await page.goto('/app/notes')
  await expect(page.getByTestId('notes-list')).toContainText('Strong baseline')
  await expect(page.getByTestId('notes-list').getByRole('link', { name: firstTitle })).toBeVisible()

  // Overview counts come from the API.
  await page.goto('/app/overview')
  await expect(page.getByTestId('library-total')).toHaveText('3')
})

test('import BibTeX with preview, then duplicates are detected on re-import', async ({ page }, info) => {
  await signUp(page)
  const file = info.outputPath('refs.bib')
  await (await import('node:fs/promises')).writeFile(file, BIB)
  await page.goto('/app/library')
  await page.getByTestId('open-import').first().click()
  await page.getByTestId('import-file').setInputFiles(file)
  await page.getByTestId('import-preview').click()
  await expect(page.getByTestId('import-counts')).toContainText('New: 1')
  await expect(page.getByTestId('import-counts')).toContainText('Duplicate in file: 1')
  await expect(page.getByTestId('import-counts')).toContainText('Error: 1')
  await noSeriousA11yIssues(page)
  await page.getByTestId('import-commit').click()
  await expect(page.getByTestId('import-report')).toContainText('Imported 1 references')
  await page.getByRole('button', { name: 'Close' }).last().click()
  await expect(page.getByTestId('library-table')).toContainText('A Paper From My Old Library')
  // Second import of the same file: nothing new.
  await page.getByTestId('open-import').first().click()
  await page.getByTestId('import-file').setInputFiles(file)
  await page.getByTestId('import-preview').click()
  await expect(page.getByTestId('import-counts')).toContainText('Already in library: 1')
  await expect(page.getByTestId('import-commit')).toBeDisabled()
})

test("another user's library item URL shows nothing of it", async ({ page, browser }) => {
  await signUp(page)
  await page.goto('/app/discover?source=local&q=retrieval')
  await page.getByTestId('results-list').getByTestId('save-to-library').first().click()
  await page.getByTestId('in-library').first().click()
  await expect(page).toHaveURL(/item=[0-9a-f-]{36}/)
  const url = new URL(page.url())
  const other = await browser.newPage({ baseURL: url.origin })
  await signUp(other, uniqueEmail('intruder'))
  await other.goto(url.pathname + url.search)
  await expect(other.getByTestId('library-empty')).toBeVisible()
  await expect(other.getByTestId('item-panel')).toHaveCount(0)
  await other.close()
})
