import { test, type Page } from '@playwright/test'
import { writeFile } from 'node:fs/promises'
import { signUp } from './helpers.ts'

// Not a regression test: review screenshots of the real library flows when SHOTS=1 (into docs/screenshots/$SHOTS_DIR).
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
const dir = process.env.SHOTS_DIR ?? 'latest'

async function seed(page: Page) {
  await signUp(page)
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  const h = { 'X-CSRFToken': csrf }
  const project = await (await page.request.post('/api/v1/projects', { data: { title: 'Citation recommendation for thesis', question: 'Does combining text similarity with citation-graph propagation improve must-cite recall?' }, headers: h })).json()
  const search = await (await page.request.get('/api/v1/papers/search?source=local&q=retrieval&per_page=12')).json()
  const ids: string[] = search.results.map((p: { id: string }) => p.id)
  const saved = await (await page.request.post('/api/v1/library/items/bulk-save', { data: { paper_ids: ids.slice(0, 9), project_id: project.id }, headers: h })).json()
  const core = await (await page.request.post('/api/v1/library/collections', { data: { name: 'Core reading' }, headers: h })).json()
  await page.request.post('/api/v1/library/collections', { data: { name: 'Graph methods', parent_id: core.id }, headers: h })
  await page.request.post('/api/v1/library/collections', { data: { name: 'Baselines' }, headers: h })
  const items: string[] = saved.item_ids
  await page.request.post('/api/v1/library/items/bulk', { data: { item_ids: items.slice(0, 5), action: 'add_to_collection', value: core.id }, headers: h })
  await page.request.post('/api/v1/library/items/bulk', { data: { item_ids: items.slice(0, 3), action: 'set_status', value: 'reading' }, headers: h })
  await page.request.post('/api/v1/library/items/bulk', { data: { item_ids: items.slice(3, 5), action: 'set_status', value: 'read' }, headers: h })
  await page.request.post('/api/v1/library/items/bulk', { data: { item_ids: items.slice(0, 4), action: 'add_tag', value: 'hybrid retrieval' }, headers: h })
  await page.request.post('/api/v1/library/items/bulk', { data: { item_ids: items.slice(1, 3), action: 'add_tag', value: 'baseline' }, headers: h })
  await page.request.post('/api/v1/notes', { data: { title: 'Why this matters', body: 'Uses graph structure to fuse lexical and dense retrieval.\nCompare with our propagation step in chapter 3.', library_item_id: items[0], project_id: project.id }, headers: h })
  await page.request.post('/api/v1/notes', { data: { title: 'Evaluation idea', body: 'Measure must-cite recall@20 against the 2024 corpus split.', project_id: project.id }, headers: h })
  await page.addInitScript((id) => localStorage.setItem('ira.project', id), project.id)
  return { project: project.id, item: items[0], ids }
}

const BIB = `@article{karpukhin2020,
  title = {Dense Passage Retrieval for Open-Domain Question Answering},
  author = {Karpukhin, Vladimir and Oguz, Barlas}, year = {2020}, journal = {EMNLP}}
@inproceedings{lewis2020, title = {Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks},
  author = {Lewis, Patrick}, year = 2020, eprint = {2005.11401}, archivePrefix = {arXiv}}
@misc{dup, title = {Retrieval-augmented generation for knowledge-intensive NLP tasks}, year = {2020}}
@misc{broken, author = {Nobody}, year = {2001}}
`

for (const theme of ['light', 'dark'] as const) {
  for (const w of [1440, 1024, 390]) {
    test(`${theme} ${w}`, async ({ page }, info) => {
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : 844 })
      const s = await seed(page)
      const shot = async (name: string) => {
        await page.waitForLoadState('networkidle')
        await page.waitForTimeout(200)
        await page.screenshot({ path: `../docs/screenshots/${dir}/${theme}/${w}/${name}.png` })
      }
      for (const [name, path] of [
        ['overview', '/app/overview'],
        ['library', '/app/library'],
        ['library-item', `/app/library?item=${s.item}`],
        ['discover-saved', '/app/discover?source=local&q=retrieval'],
        ['project-sources', `/app/projects/${s.project}?tab=sources`],
        ['project-notes', `/app/projects/${s.project}?tab=notes`],
        ['notes', '/app/notes'],
        ['paper-in-library', `/app/papers/${s.ids[0]}`],
      ] as const) {
        await page.goto(path)
        await shot(name)
      }
      await page.goto('/app/library')
      await page.getByRole('checkbox', { name: 'Select all' }).check()
      await shot('library-bulk')
      const f = info.outputPath('refs.bib')
      await writeFile(f, BIB)
      await page.getByTestId('open-import').first().click()
      await page.getByTestId('import-file').setInputFiles(f)
      await page.getByTestId('import-preview').click()
      await page.getByTestId('import-counts').waitFor()
      await shot('import-preview')
    })
  }
}
