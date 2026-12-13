# IRA frontend (Phase 1 prototype)

Vue 3.5 · Vite 8 · TypeScript 6.0 · Pinia · Vue Router · vue-i18n · Tailwind 4 · reka-ui · Lucide.

**All data here is prototype fixture data**, labelled in the UI. Paper metadata = 28 real records from
the owner's arXiv corpus (`arxiv-similar-paper-retrieval`, MIT); projects, notes, counts are invented.

```bash
npm ci
npm run dev          # http://localhost:5173
npm run typecheck    # vue-tsc
npm run lint         # eslint
npm run test         # vitest unit tests
npm run e2e          # playwright (uses system Chrome; PW_CHANNEL=chromium to use bundled)
SHOTS=1 SHOTS_DIR=phaseN npx playwright test e2e/screenshots.spec.ts e2e/auth-shots.spec.ts
```

Prototype switches: `?state=loading|error|empty|partial` on Discover, `?state=empty` on Overview,
`?future` (or Settings → "Show future screen mockups") reveals V1 mockups (Explore, Reviews).
