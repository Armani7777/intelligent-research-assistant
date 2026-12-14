import { test, expect } from '@playwright/test'
import { signUp } from './helpers.ts'

// Not a regression test: review screenshots for Phase 8 when SHOTS=1.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
test.skip(process.env.IRA_E2E_OPENALEX === 'live', 'uses the local fake provider')
const dir = process.env.SHOTS_DIR ?? 'latest'

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 1024, 390]) {
    test(`${theme} ${w}`, async ({ page }) => {
      test.setTimeout(120_000)
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      await signUp(page)
      const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
      const hd = { 'X-CSRFToken': csrf }
      const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Citation recommendation for thesis' }, headers: hd })).json()
      const found = await (await page.request.get('/api/v1/papers/search?source=local&q=retrieval&per_page=10')).json()
      await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: found.results.slice(0, 6).map((x: { id: string }) => x.id), project_id: project.id }, headers: hd })
      // The citation map is seeded with DPR, whose real OpenAlex neighbourhood is recorded for the local fake provider.
      const dpr = await (await page.request.get('/api/v1/papers/search?source=local&q=Dense%20Passage%20Retrieval%20Open-Domain&per_page=10')).json()
      const dprPaper = dpr.results.find((x: { title: string }) => x.title.startsWith('Dense Passage Retrieval'))
      const review = await (await page.request.post(`/api/v1/projects/${project.id}/reviews`, { data: { title: 'Dense vs sparse retrieval', question: 'Does dense retrieval beat BM25 for citation recommendation?' }, headers: hd })).json()
      await page.request.post(`/api/v1/reviews/${review.id}/entries`, { data: { from_project: true }, headers: hd })
      const col = await (await page.request.post(`/api/v1/reviews/${review.id}/columns`, { data: { name: 'Method', kind: 'choice', choices: ['Dense', 'Sparse', 'Hybrid'] }, headers: hd })).json()
      const num = await (await page.request.post(`/api/v1/reviews/${review.id}/columns`, { data: { name: 'Recall@20', kind: 'number' }, headers: hd })).json()
      const entries = (await (await page.request.get(`/api/v1/reviews/${review.id}/entries`)).json()) as { id: string }[]
      const plan: [string, string, string, string][] = [['included', '', 'Dense', '0.79'], ['included', '', 'Hybrid', '0.83'], ['excluded', 'Off-topic', '', ''], ['maybe', '', 'Sparse', '0.61'], ['excluded', 'Wrong study type', '', '']]
      for (const [i, [decision, reason, m, r]] of plan.entries()) {
        await page.request.patch(`/api/v1/review-entries/${entries[i]!.id}`, { data: { decision, reason }, headers: hd })
        if (m) await page.request.put(`/api/v1/review-entries/${entries[i]!.id}/cells/${col.id}`, { data: { value: m }, headers: hd })
        if (r) await page.request.put(`/api/v1/review-entries/${entries[i]!.id}/cells/${num.id}`, { data: { value: r }, headers: hd })
      }
      const shot = async (name: string) => { await page.waitForLoadState('networkidle'); await page.waitForTimeout(400); await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` }) }

      await page.goto(`/app/reviews/${review.id}`)
      await expect(page.getByTestId('review-table').locator('tbody tr')).toHaveCount(6)
      await shot('review-matrix')
      await page.getByRole('button', { name: 'Add column' }).click()
      await shot('review-add-column')
      await page.keyboard.press('Escape')

      await page.goto(`/app/projects/${project.id}`)
      await expect(page.getByLabel('Project context')).toHaveValue(String(project.id))
      if (w < 1024) await page.getByTestId('mobile-menu').click()
      await page.getByRole('link', { name: 'Explore' }).first().click()
      await shot('explore-empty')
      await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: [dprPaper.id], project_id: project.id }, headers: hd })
      await page.reload()
      await page.getByRole('list', { name: 'Library papers' }).getByRole('button', { name: /Dense Passage Retrieval/ }).click()
      await page.getByLabel('Papers per side (most cited)').selectOption('10')
      await page.getByTestId('build-graph').click()
      await expect(page.getByTestId('graph-map')).toHaveAttribute('aria-label', /Citation map with 20 papers/)
      await page.getByTestId('graph-map').getByRole('button').nth(3).click()
      await shot('explore-map')
      await page.getByRole('tab', { name: /^List/ }).click()
      await shot('explore-list')
    })
  }
}
