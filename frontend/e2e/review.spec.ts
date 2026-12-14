import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

async function setup(page: Page) {
  await signUp(page)
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const h = { 'X-CSRFToken': csrf }
  const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Retrieval survey' }, headers: h })).json()
  const found = await (await page.request.get('/api/v1/papers/search?source=local&q=retrieval&per_page=10')).json()
  const saved = await (await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: found.results.slice(0, 3).map((p: { id: string }) => p.id), project_id: project.id }, headers: h })).json()
  await page.request.post(`/api/v1/library/items/${saved.item_ids[0]}/files`, { multipart: { file: { name: 'synthetic-text.pdf', mimeType: 'application/pdf', buffer: await readFile(PDFS + 'synthetic-text.pdf') } }, headers: h })
  await expect.poll(async () => (await (await page.request.get(`/api/v1/library/items/${saved.item_ids[0]}/files`)).json())[0].status, { timeout: 20_000 }).toBe('ready')
  return { project, items: saved.item_ids as string[] }
}

test('review: screen with reasons, typed columns, evidence from the PDF, CSV export, reload', async ({ page }) => {
  test.setTimeout(90_000)
  const { project } = await setup(page)
  await page.goto(`/app/projects/${project.id}?tab=reviews`)
  await page.getByRole('button', { name: 'New review' }).click()
  await page.getByLabel('Review title').fill('Dense retrieval review')
  await page.getByLabel('Review question').fill('Does dense retrieval beat BM25 on open-domain QA?')
  await page.getByRole('button', { name: 'Create review' }).click()
  await expect(page).toHaveURL(/\/app\/reviews\/[0-9a-f-]{36}$/)
  const table = page.getByTestId('review-table')
  await expect(table.locator('tbody tr')).toHaveCount(3)
  const summary = page.getByRole('region', { name: 'Screening summary' })
  await expect(summary).toContainText('To screen3')

  const rows = table.locator('tbody tr')
  // Exclude needs a reason.
  await rows.nth(1).getByLabel(/^Decision for/).selectOption('excluded')
  const reason = rows.nth(1).getByLabel(/^Exclusion reason for/)
  await expect(reason).toBeVisible()
  await reason.selectOption('Off-topic')
  await rows.nth(0).getByLabel(/^Decision for/).selectOption('included')
  await expect(summary).toContainText('Included1')
  await expect(summary).toContainText('Excluded1')
  await expect(page.getByText('Excluded because: Off-topic: 1')).toBeVisible()

  // A choice column and a number column.
  await page.getByRole('button', { name: 'Add column' }).click()
  await page.getByLabel('Column name').fill('Dataset')
  await page.getByLabel('Type').selectOption('choice')
  await page.getByLabel('Choices (one per line)').fill('NQ\nMS MARCO')
  await page.getByRole('button', { name: 'Save' }).click()
  await page.getByRole('button', { name: 'Add column' }).click()
  await page.getByLabel('Column name').fill('Recall@20')
  await page.getByLabel('Type').selectOption('number')
  await page.getByRole('button', { name: 'Save' }).click()
  await rows.nth(0).getByLabel(/^Dataset:/).selectOption('NQ')
  const recall = rows.nth(0).getByLabel(/^Recall@20:/)
  await recall.fill('high')
  await recall.press('Tab')
  await expect(page.getByText('Enter a number.')).toBeVisible()
  await recall.fill('0,79')
  await recall.press('Tab')
  await expect(recall).toHaveValue('0.79')

  // Evidence from the paper's own PDF.
  await rows.nth(0).getByRole('button', { name: /^Evidence for Dataset/ }).click()
  const drawer = page.getByRole('dialog')
  await drawer.getByPlaceholder("Search this paper's PDF").fill('retrieval')
  await drawer.getByRole('button', { name: 'Search' }).click()
  await drawer.getByRole('button', { name: 'Use as evidence' }).first().click()
  await expect(rows.nth(0).getByRole('button', { name: /^Evidence for Dataset/ })).toHaveText(/p\. \d/)

  // Reload: everything persisted.
  await page.reload()
  await expect(rows.nth(0).getByLabel(/^Dataset:/)).toHaveValue('NQ')
  await expect(rows.nth(0).getByLabel(/^Recall@20:/)).toHaveValue('0.79')
  await expect(rows.nth(1).getByLabel(/^Exclusion reason for/)).toHaveValue('Off-topic')

  // CSV export.
  const id = page.url().split('/').pop()!
  const csv = await (await page.request.get(`/api/v1/reviews/${id}/export?format=csv`)).text()
  const lines = csv.trim().split('\n')
  expect(lines[0]).toBe('title,authors,year,venue,doi,decision,reason,note,Dataset,Dataset — evidence,Recall@20,Recall@20 — evidence')
  expect(lines[1]).toMatch(/,included,,,NQ,"p\. \d+: ""[^"]+""",0\.79,$/)
  expect(lines[2]).toContain(',excluded,Off-topic,')

  // Filter tabs.
  await page.getByRole('radio', { name: /^Excluded/ }).click()
  await expect(table.locator('tbody tr')).toHaveCount(1)

  const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(axe.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([])
})

test('citation map: build from recorded OpenAlex data, filter, list, save, reopen, save a paper', async ({ page }) => {
  test.setTimeout(90_000)
  test.skip(process.env.IRA_E2E_OPENALEX === 'live', 'uses the local fake provider')
  const { project } = await setup(page)
  // DPR is the paper whose real OpenAlex neighbourhood the local fake provider serves.
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const dpr = (await (await page.request.get('/api/v1/papers/search?source=local&q=Dense%20Passage%20Retrieval%20Open-Domain&per_page=10')).json()).results.find((x: { title: string }) => x.title.startsWith('Dense Passage Retrieval'))
  await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: [dpr.id], project_id: project.id }, headers: { 'X-CSRFToken': csrf } })
  await page.goto(`/app/projects/${project.id}`)
  await expect(page.getByLabel('Project context')).toHaveValue(String(project.id))
  await page.getByRole('link', { name: 'Explore' }).click()
  const seeds = page.getByRole('list', { name: 'Library papers' })
  // A paper OpenAlex does not know gets an honest error, not an empty or invented map.
  await seeds.getByRole('button').filter({ hasNotText: 'Dense Passage Retrieval' }).first().click()
  await page.getByTestId('build-graph').click()
  await expect(page.getByRole('alert')).toContainText('OpenAlex does not know this paper')
  await seeds.getByRole('button', { name: /Dense Passage Retrieval/ }).click()
  await page.getByLabel('Papers per side (most cited)').selectOption('10')
  await page.getByTestId('build-graph').click()
  const map = page.getByTestId('graph-map')
  await expect(map).toBeVisible()
  await expect(map).toHaveAttribute('aria-label', /Citation map with 20 papers and \d+ citation links/)
  await expect(page.getByText(/Source: OpenAlex \(CC0\)/)).toContainText('Showing 10 of 44 references')

  // Filters.
  await page.getByRole('group', { name: 'Show' }).getByRole('button', { name: 'Citing papers' }).click()
  await expect(map).toHaveAttribute('aria-label', /Citation map with 11 papers/)
  await page.getByLabel('Min. citations').fill('20000')
  const label = await map.getAttribute('aria-label')
  expect(Number(label!.match(/with (\d+) papers/)![1])).toBeLessThan(11)
  await page.getByLabel('Min. citations').fill('0')

  // Details and save to library.
  await map.getByRole('button').nth(1).click()
  const details = page.getByRole('complementary', { name: 'Details' })
  await expect(details).toContainText('References')
  await details.getByRole('button', { name: 'Save to library' }).click()
  await expect(details.getByText('In library')).toBeVisible()

  // List view.
  await page.getByRole('tab', { name: /^List/ }).click()
  await expect(page.getByTestId('graph-list').locator('tbody tr')).toHaveCount(11)

  // Save, reload, reopen.
  await page.getByLabel('Map name').fill('DPR references')
  await page.getByRole('button', { name: 'Save map' }).click()
  await page.reload()
  await page.getByRole('region', { name: 'Saved maps' }).getByRole('button', { name: /^DPR references ·/ }).click()
  await expect(page.getByText('Saved map: DPR references')).toBeVisible()
  await expect(page.getByTestId('graph-map')).toHaveAttribute('aria-label', /Citation map with 11 papers/)

  const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(axe.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([])
})
