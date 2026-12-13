import { test, expect } from '@playwright/test'
import { signUp } from './helpers.ts'

test.beforeEach(async ({ page }) => {
  await signUp(page)
})

test('local corpus search: real results, URL state survives detail and back', async ({ page }) => {
  await page.goto('/app/discover?source=local')
  await expect(page.getByText('Search the literature')).toBeVisible()
  await page.getByLabel('Describe your research question or enter keywords').fill('retrieval')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page).toHaveURL(/q=retrieval/)
  await expect(page.getByTestId('result-count')).toContainText('of')
  await expect(page.getByText('Ranked by PostgreSQL full-text search')).toBeVisible()
  await page.getByRole('radio', { name: 'Table view' }).click()
  await expect(page.getByTestId('results-table')).toBeVisible()
  const firstTitle = await page.getByTestId('results-table').getByRole('link').first().innerText()
  await page.getByTestId('results-table').getByRole('link').first().click()
  await expect(page).toHaveURL(/\/app\/papers\/[0-9a-f-]{36}$/)
  await expect(page.getByRole('heading', { name: firstTitle })).toBeVisible()
  await expect(page.getByText(/arxiv-corpus/)).toBeVisible() // provenance shown
  await page.reload()
  await expect(page.getByRole('heading', { name: firstTitle })).toBeVisible()
  await page.goBack()
  await expect(page).toHaveURL(/view=table/)
  await expect(page.getByTestId('results-table')).toBeVisible()
})

test('no results shows guidance', async ({ page }) => {
  await page.goto('/app/discover?source=local&q=zzzyyyxxx')
  await expect(page.getByText('No papers match this query')).toBeVisible()
})

test('provider outage is visible with retry and request id', async ({ page }) => {
  test.skip(process.env.IRA_E2E_OPENALEX === 'live', 'only with the dead-port provider')
  await page.goto('/app/discover?q=anything-uncached-' + Date.now())
  await expect(page.getByTestId('search-error')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByTestId('search-error')).toContainText('Request ID')
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible()
})
