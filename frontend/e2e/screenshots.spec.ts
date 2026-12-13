import { test } from '@playwright/test'
import { signUp } from './helpers.ts'

// Not a regression test: produces review screenshots into ../docs/screenshots/phase1 when SHOTS=1.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
test.beforeEach(async ({ page }) => {
  await signUp(page)
  const csrf = (await page.context().cookies()).find((c) => c.name === 'csrftoken')!.value
  for (const [title, question] of [
    ['Citation recommendation for thesis', 'Does combining text similarity with citation-graph propagation improve must-cite recall?'],
    ['LLM agents in software engineering', 'How are LLM agents evaluated on real repository tasks?'],
  ]) await page.request.post('/api/v1/projects', { data: { title, question }, headers: { 'X-CSRFToken': csrf } })
})

const screens = [
  ['overview', '/app/overview'], ['projects', '/app/projects'], ['discover', '/app/discover?q=retrieval'], ['discover-table', '/app/discover?q=retrieval&view=table'],
  ['library', '/app/library'], ['reader', '/app/read/p01'], ['document', '/app/documents/d1'], ['paper', '/app/papers/p03'],
  ['discover-error', '/app/discover?state=error'], ['discover-loading', '/app/discover?state=loading'], ['overview-empty', '/app/overview?state=empty'],
  ['explore-future', '/app/explore?future'], ['review-future', '/app/reviews/r1?future'],
] as const
const widths = [1440, 1024, 768, 390]

for (const theme of ['light', 'dark'] as const) {
  for (const w of widths) {
    test(`${theme} ${w}`, async ({ page }) => {
      await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
      await page.setViewportSize({ width: w, height: w >= 1024 ? 900 : w === 768 ? 1024 : 844 })
      for (const [name, path] of screens) {
        if (w < 1440 && (name.includes('error') || name.includes('loading') || name.includes('empty') || name.includes('future') || name === 'paper' || name === 'discover-table') && w !== 390) continue
        await page.goto(path)
        await page.waitForLoadState('networkidle')
        await page.waitForTimeout(150)
        await page.screenshot({ path: `../docs/screenshots/${process.env.SHOTS_DIR ?? 'latest'}/${theme}/${w}/${name}.png` })
      }
    })
  }
}
