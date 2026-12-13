import { test } from '@playwright/test'

test.skip(!process.env.SHOTS, 'set SHOTS=1 to capture screenshots')
for (const theme of ['light', 'dark'] as const) {
  test(`auth screens ${theme}`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('ira.theme', t), theme)
    await page.setViewportSize({ width: 1440, height: 900 })
    for (const name of ['login', 'register']) {
      await page.goto(`/${name}`)
      await page.waitForLoadState('networkidle')
      await page.screenshot({ path: `../docs/screenshots/${process.env.SHOTS_DIR ?? 'latest'}/${theme}-${name}.png` })
    }
  })
}
