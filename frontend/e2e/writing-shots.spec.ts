import { test, expect } from '@playwright/test'
import { signUp } from './helpers.ts'

// Not a regression test: review screenshots for Phase 7 when SHOTS=1.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
const dir = process.env.SHOTS_DIR ?? 'latest'

const p = (...content: object[]) => ({ type: 'paragraph', content })
const tx = (text: string, marks?: object[]) => ({ type: 'text', text, ...(marks ? { marks } : {}) })
const h = (level: number, text: string) => ({ type: 'heading', attrs: { level }, content: [tx(text)] })
const cite = (ids: string[], locator = '') => ({ type: 'citation', attrs: { id: crypto.randomUUID(), items: ids.map((item_id, i) => ({ item_id, locator: i === 0 ? locator : '' })) } })

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 1024, 390]) {
    test(`${theme} ${w}`, async ({ page }) => {
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      await signUp(page)
      const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
      const hd = { 'X-CSRFToken': csrf }
      const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Citation recommendation for thesis' }, headers: hd })).json()
      const found = await (await page.request.get('/api/v1/papers/search?source=local&q=graph%20retrieval&per_page=10')).json()
      const saved = await (await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: found.results.slice(0, 4).map((x: { id: string }) => x.id), project_id: project.id }, headers: hd })).json()
      const ids: string[] = saved.item_ids
      const doc = await (await page.request.post(`/api/v1/projects/${project.id}/documents`, { data: { title: 'Chapter 2 — Related work' }, headers: hd })).json()
      await page.request.post(`/api/v1/projects/${project.id}/documents`, { data: { title: 'Methods draft', citation_style: 'ieee' }, headers: hd })
      const content = { type: 'doc', content: [
        h(1, 'Retrieval for citation recommendation'),
        p(tx('Graph-based retrieval propagates relevance along citation edges, which helps when the query paper shares few terms with its references '), cite([ids[0]!, ids[1]!], '4'), tx('.')),
        h(2, 'Dense and sparse retrieval'),
        p(tx('Dense retrievers', [{ type: 'bold' }]), tx(' encode queries and papers into one vector space '), cite([ids[2]!]), tx(', while lexical baselines stay strong on rare terms.')),
        { type: 'bulletList', content: [
          { type: 'listItem', content: [p(tx('Recall at 20 is the main metric for must-cite papers.'))] },
          { type: 'listItem', content: [p(tx('Latency matters less than coverage for a thesis workflow.'))] },
        ] },
        h(2, 'Open questions'),
        p(tx('Whether propagation helps for very recent preprints is still open '), cite([ids[3]!]), tx('.')),
      ] }
      await page.request.patch(`/api/v1/documents/${doc.id}`, { data: { base_revision: 1, content }, headers: hd })
      const shot = async (name: string) => { await page.waitForLoadState('networkidle'); await page.waitForTimeout(400); await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` }) }

      await page.goto(`/app/documents/${doc.id}`)
      await expect(page.locator('.citation-node button').first()).toHaveText(/\(/)
      await shot('document')
      await page.getByRole('button', { name: 'Insert citation' }).click()
      await page.getByRole('dialog').getByRole('checkbox').first().check()
      await shot('citation-picker')
      await page.keyboard.press('Escape')
      await page.getByLabel('Citation style').selectOption('ieee')
      await expect(page.locator('.citation-node button').first()).toHaveText(/^\[/)
      await page.getByRole('region', { name: 'References' }).scrollIntoViewIfNeeded()
      await shot('document-ieee-references')
      await page.getByRole('button', { name: 'Versions' }).click()
      await expect(page.getByRole('dialog')).toContainText('Autosave')
      await shot('versions')
      await page.keyboard.press('Escape')
      if (w >= 1280) await page.getByRole('complementary', { name: 'Sources' }).getByRole('button', { name: 'Fix citation details' }).first().click()
      else { await page.getByRole('button', { name: 'Sources' }).click(); await page.getByRole('dialog').getByRole('button', { name: 'Fix citation details' }).first().click() }
      await expect(page.getByRole('dialog').getByLabel('Title')).not.toHaveValue('')
      await shot('fix-metadata')
      await page.keyboard.press('Escape')
      // Another tab saves first: this one shows the conflict banner.
      const cur = await (await page.request.get(`/api/v1/documents/${doc.id}`)).json()
      await page.request.patch(`/api/v1/documents/${doc.id}`, { data: { base_revision: cur.revision, title: 'Chapter 2 — Related work (edited elsewhere)' }, headers: hd })
      await page.locator('.ProseMirror p').last().click({ position: { x: 5, y: 5 } })
      await page.keyboard.press('Control+End')
      await page.keyboard.type(' More text.')
      await expect(page.getByRole('alert')).toContainText('changed in another tab')
      await page.evaluate(() => window.scrollTo(0, 0))
      await shot('conflict')
      await page.getByRole('button', { name: 'Keep my version' }).click()
      await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()
      await page.goto(`/app/projects/${project.id}?tab=documents`)
      await expect(page.getByText('Methods draft')).toBeVisible()
      await shot('project-documents')
    })
  }
}
