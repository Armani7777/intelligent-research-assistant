import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { signUp } from './helpers.ts'

test.beforeEach(async ({ page }) => {
  await signUp(page)
})

const core = ['/app/overview', '/app/discover', '/app/library', '/app/read/p01', '/app/documents/d1', '/app/papers/p01', '/app/projects', '/app/settings']
const prototypeRoutes = ['/app/discover', '/app/library', '/app/read/p01', '/app/documents/d1', '/app/papers/p01']

test('deep links work after reload; prototype screens stay labelled', async ({ page }) => {
  for (const path of prototypeRoutes) {
    await page.goto(path)
    await page.reload()
    await page.waitForLoadState('networkidle')
    await expect(page.locator('main#main')).toBeVisible()
    await expect(page.getByTestId('prototype-badge').first()).toBeVisible()
  }
})

test('skip link and keyboard reach the main navigation', async ({ page }) => {
  await page.goto('/app/overview')
  await page.waitForLoadState('networkidle')
  await page.keyboard.press('Tab')
  await expect(page.getByText('Skip to main content')).toBeFocused()
  await page.keyboard.press('Tab') // project selector
  await page.keyboard.press('Tab') // Overview link
  await expect(page.getByRole('link', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter') // Projects
  await expect(page).toHaveURL(/\/app\/projects/)
})

test('discover filters live in the URL and survive back navigation', async ({ page }) => {
  await page.goto('/app/discover?q=retrieval&view=table')
  await expect(page.getByTestId('results-table')).toBeVisible()
  await page.getByRole('link', { name: /GRASP/ }).first().click()
  await expect(page).toHaveURL(/\/app\/papers\/p01/)
  await page.goBack()
  await expect(page).toHaveURL(/view=table/)
  await expect(page.getByTestId('results-table')).toBeVisible()
})

test('theme switch toggles dark class and persists', async ({ page }) => {
  await page.goto('/app/overview')
  await page.getByTestId('theme-dark').click()
  await expect(page.locator('html')).toHaveClass(/dark/)
  await page.reload()
  await expect(page.locator('html')).toHaveClass(/dark/)
})

for (const theme of ['light', 'dark'] as const) {
  test(`axe: no serious or critical violations (${theme})`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
    const failures: string[] = []
    for (const path of core) {
      await page.goto(path)
      await page.waitForLoadState('networkidle')
      const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
      for (const v of r.violations.filter((x) => x.impact === 'serious' || x.impact === 'critical')) {
        failures.push(`${path} ${v.id} (${v.nodes.length}): ${v.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(' | ')}`)
      }
    }
    expect(failures, failures.join('\n')).toEqual([])
  })
}
