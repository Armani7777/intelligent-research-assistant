import { test, expect } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import { signUp } from './helpers.ts'

const PDFS = fileURLToPath(new URL('../../backend/tests/fixtures/pdfs/', import.meta.url))

test('assistant: consent, grounded answer citing a PDF page, reload; evidence finder still works without AI', async ({ page }) => {
  // The Claude API here is the local test stand-in (see playwright.config.ts): no key, no spend, fixed answer text.
  await signUp(page)
  await page.goto('/app/discover?source=local&q=retrieval')
  await page.getByTestId('results-list').getByTestId('save-to-library').first().click()
  await page.getByTestId('in-library').first().click()
  await page.getByTestId('item-panel').getByTestId('pdf-input').setInputFiles(PDFS + 'synthetic-text.pdf')
  await expect(page.getByTestId('item-panel').getByTestId('file-status')).toHaveText('Text ready', { timeout: 20_000 })

  await page.goto('/app/assistant')
  await expect(page.getByTestId('assistant-status')).toContainText('AI answers on (claude-opus-5-5)')
  // Nothing is sent before consent; the disclosure says what goes where.
  await expect(page.getByTestId('consent')).toContainText("sent to Anthropic's Claude API")
  await page.getByTestId('consent-accept').click()
  await page.getByTestId('question').fill('How are hybrid retrieval lexical scores combined?')
  await page.getByTestId('ask-submit').click()
  const msg = page.getByTestId('messages').getByRole('listitem').first()
  await expect(msg).toContainText('Test provider answer')
  await msg.getByTestId('source-chip').first().click()
  await expect(msg.getByTestId('source-detail')).toContainText(/PDF · page [123]/)
  await expect(msg.getByTestId('message-meta')).toContainText('claude-opus-5-5 ·')
  await expect(page.getByTestId('budget')).toContainText(/This month: \$\d+\.\d{4} of \$1000\.00/)
  await page.reload()
  await expect(page.getByTestId('messages').getByRole('listitem')).toHaveCount(1)
  await msg.getByTestId('source-chip').first().click()
  await msg.getByRole('link', { name: /Open at page/ }).click()
  await expect(page).toHaveURL(/\/app\/read\/[0-9a-f-]{36}\?page=[123]/)

  // Evidence finder (no AI).
  await page.goto('/app/assistant?tab=passages')
  await page.getByTestId('ask-input').fill('hybrid retrieval lexical scores')
  await page.getByRole('button', { name: 'Find passages' }).click()
  await expect(page).toHaveURL(/q=hybrid/)
  await expect(page.getByTestId('passages').getByRole('listitem').first()).toContainText(/PDF · page [123]/)
  await expect(page.getByTestId('passages').locator('mark').first()).toBeVisible()
  await page.getByTestId('open-at-page').nth(0).click()
  await expect(page).toHaveURL(/\/app\/read\/[0-9a-f-]{36}\?page=[123]/)
  await expect(page.getByTestId('pdf-page')).toHaveCount(3)

  await page.goto('/app/assistant?q=zzqqxx')
  await expect(page.getByTestId('no-passages')).toBeVisible()
})

test('recommendations: project tab and library panel; saving one removes it from the next run', async ({ page }) => {
  await signUp(page)
  await page.goto('/app/projects')
  await page.getByRole('button', { name: 'New project' }).first().click()
  await page.getByLabel('Title').fill('Graph retrieval')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('heading', { name: 'Graph retrieval' })).toBeVisible()
  await expect(page.getByTestId('project-selector')).not.toHaveValue('')
  const projectUrl = page.url()
  await page.goto('/app/discover?source=local&q=graph%20retrieval')
  await page.getByTestId('results-list').getByTestId('save-to-library').first().click()
  await expect(page.getByTestId('in-library')).toHaveCount(1)

  await page.goto(projectUrl + '?tab=related')
  await page.getByTestId('run-recommendations').click()
  const list = page.getByTestId('rec-list')
  await expect(list.getByRole('listitem').first()).toBeVisible()
  await expect(page.getByTestId('rec-meta')).toContainText('1 seed papers · lexical-seed v1')
  await expect(list.getByText('Shares:').first()).toBeVisible()
  const first = (await list.getByRole('listitem').first().getByRole('link').innerText()).trim()
  await list.getByRole('listitem').first().getByTestId('save-to-library').click()
  await expect(list.getByRole('listitem').first().getByTestId('in-library')).toBeVisible()
  await page.getByTestId('run-recommendations').click()
  await expect(page.getByTestId('rec-meta')).toContainText('2 seed papers')
  await expect(list.getByRole('link', { name: first, exact: true })).toHaveCount(0)

  // Library side panel: related papers for one item.
  await page.goto('/app/library')
  await page.getByTestId('library-table').getByRole('button').first().click()
  await page.getByTestId('item-panel').getByTestId('run-recommendations').click()
  await expect(page.getByTestId('item-panel').getByTestId('rec-list').getByRole('listitem')).toHaveCount(5)
})

test('paper 2 model: connected badge, recommendations from the recorded OpenAlex neighbourhood with reasons', async ({ page }) => {
  test.setTimeout(120_000)
  test.skip(process.env.IRA_E2E_OPENALEX === 'live', 'uses the local fake provider')
  await signUp(page)
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const h = { 'X-CSRFToken': csrf }
  const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Retrieval for open-domain QA', description: 'Dense passage retrieval and BM25 for open-domain question answering.' }, headers: h })).json()
  const dpr = (await (await page.request.get('/api/v1/papers/search?source=local&q=Dense%20Passage%20Retrieval%20Open-Domain&per_page=10')).json()).results.find((x: { title: string }) => x.title.startsWith('Dense Passage Retrieval'))
  await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: [dpr.id], project_id: project.id }, headers: h })

  await page.goto(`/app/projects/${project.id}?tab=related`)
  await page.getByTestId('rec-algorithm').selectOption('text-graph-ppr')
  await expect(page.getByTestId('paper2-connected')).toHaveText('Paper 2 model connected')
  await page.getByTestId('run-recommendations').click()
  const list = page.getByTestId('rec-list')
  await expect(list.getByRole('listitem').first()).toBeVisible({ timeout: 60_000 })
  await expect(page.getByTestId('rec-meta')).toContainText('from OpenAlex, 1 project papers as seeds · text-graph-ppr v1')
  await expect(list.getByText(/^Linked to your papers: Dense Passage Retrieval/).first()).toBeVisible()
  await expect(list.getByRole('link', { name: /^Dense Passage Retrieval for Open-Domain/ })).toHaveCount(0)
  await page.screenshot({ path: '../docs/screenshots/paper2/related-tab-1440.png', fullPage: true })
})
