import { test } from '@playwright/test'

// Not a regression test: produces review screenshots into ../docs/screenshots/phase1 when SHOTS=1.
test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')

const screens = [
  ['overview', '/app/overview'], ['discover', '/app/discover?q=retrieval'], ['discover-table', '/app/discover?q=retrieval&view=table'],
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
        await page.screenshot({ path: `../docs/screenshots/phase1/${theme}/${w}/${name}.png` })
      }
    })
  }
}
