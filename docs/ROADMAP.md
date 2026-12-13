# Roadmap

Each phase ends at a **gate**: handoff report (template in MASTER_PLAN §9), STATUS.md updated, **STOP for owner approval**. Estimates are rough working-session counts for one agent, not calendar promises.

| Phase | Goal | Release | Gate (must be demonstrated) | Owner inputs | Est. |
|---|---|---|---|---|---|
| 0 | Repository + feasibility audit | — | This doc set | — | done |
| 1 | Design prototype + app shell (frontend only, fixture data labelled) | — | Light/dark screenshots of 6 core screens + tablet; keyboard + contrast checks pass | Visual approval | 2–3 |
| 2 | Foundation + identity (Django, Postgres, auth, projects, CI, Compose) | MVP-A | Fresh install reproducible; register → login → project → archive; isolation tests | Machine specs (B3) | 2–3 |
| 3 | Metadata + search (OpenAlex, local JSONL/CSV import, FTS, Discover, Paper detail) | MVP-A | Real search without LLM; no invented results; provider errors visible | OpenAlex key (B4), Crossref email (B5) | 3 |
| 4 | Library + notes + BibTeX/RIS | **MVP-A gate** | find → save → organize → export persists after reload | — | 2–3 |
| 5 | PDF reading (upload, Celery parse, PDF.js, highlights) | MVP-B | Real PDF read/annotate/reopen; failed parse visible; cross-user denied | Sample PDFs | 3 |
| 6 | Algorithm registry + recommendations + grounded assistant | MVP-B | Swap test; live provider smoke test, or AI explicitly marked unverified | LLM provider + cap + consent (B6) | 3–4 |
| 7 | Writing workspace (TipTap, citations, APA/IEEE, export MD/HTML) | **MVP-B gate** | Full project → … → document flow | — | 3 |
| 8 | Graph, review matrix, screening, analytics | V1 | Each feature separately | S2 key (optional) | 4+ |
| 9 | AI writing, DOCX/LaTeX, Algorithm Lab | V1 | Reproducible run, export verified | — | 4+ |
| 10 | Validated research algorithms, evidence/contradiction | V2 | Held-out comparison vs strong baselines | Approved algorithm contract | — |
| 11 | Release readiness | — | Full regression, security, a11y, load, backup/restore, UAT | Approval for any deployment | 2 |

## Proposed Phase 1 scope (for approval)

**In scope**
1. `frontend/` scaffold: Vite 8 + Vue 3.5 + TypeScript 6.0 + Pinia + Vue Router + vue-i18n + Tailwind 4 + vendored shadcn-vue components + Lucide; ESLint/Prettier, `vue-tsc`, Vitest, Playwright (system Chrome).
2. Design tokens as CSS variables (light/dark/system), self-hosted Inter + Source Serif 4.
3. App shell: sidebar (collapsible, drawer ≤768 px), header with global search box + theme switch, project context selector, all routes from DESIGN.md; V1 routes hidden behind a "show future screens" prototype flag.
4. Component inventory from DESIGN.md with loading / empty / error / partial states.
5. Six core screens with **fixture data visibly labelled "Prototype data"**: Overview, Discover (with preview drawer), Library (collection tree + table), Reader (three-pane layout, PDF area placeholder — no PDF.js yet), Documents (three-pane editor layout, static content — no TipTap yet), Paper details. Plus static mockups of Explore and Review (future).
6. Fixtures derived from 20 real records of the owner's arXiv JSONL corpus (MIT repo), so text lengths and missing fields are realistic; no fabricated counts claimed as real.
7. Checks: Vitest for theme/i18n/router; Playwright keyboard traversal of shell; axe accessibility scan; screenshots at 1440/1024/768/390 px in light + dark → `docs/screenshots/phase1/`.

**Out of scope:** backend, real API calls, auth, PDF rendering, editor engine, graphs.

**Commands planned:** `npm create vite@latest frontend -- --template vue-ts` (then pin TS 6.0.x), `npx shadcn-vue@2 init`, `npm run lint`, `npm run typecheck`, `npm run test`, `npx playwright test`. No global installs; lockfile committed.

**Deliverable at gate:** screenshots + handoff report; STOP for visual approval.
