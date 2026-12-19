# STATUS

| Field | Value |
|---|---|
| Current phase | **B6 — Grounded assistant: built, off until a key is added** |
| Gate | **B6: STOP for owner review.** MVP is **not** complete until one live smoke test with the owner's Claude API key passes |
| Last updated | 2026-12-14 |
| Application code | Django API + Celery worker (`backend/`), Vue app (`frontend/`). Real: auth, projects, discover, library, notes, import/export, PDF reader, evidence finder, recommendations, documents with citations, review matrix, citation map. Still labelled prototypes: paper detail fixture pages |
| Repository | `Armani7777/intelligent-research-assistant` — **public** on GitHub (checked 2026-12-14; D-035). One branch per phase, each built on the previous; latest `phase-b6-assistant` |

## 1. What exists (inspected 2026-12-13)

| Item | Finding | Action |
|---|---|---|
| IRA application repository | **Does not exist.** None of the owner's 24 GitHub repositories is an IRA codebase. | New local git repository created for docs only (`ira/`, branch `main`, not pushed). |
| `Armani7777/arxiv-similar-paper-retrieval` (MIT, public) | Research code + two 10,000-record arXiv corpora in **JSONL**, not CSV. Fields: `arxiv_id, title, abstract, authors, categories, primary_category, publication_date, updated_date, pdf_url, collected_at`. | Read-only. Becomes the first local-corpus import fixture (Phase 3). Importer maps both this schema and the CSV schema in the plan (`id, title, category, …, summary_word_count`). |
| Thesis research workspace (`thesis/` in project files) | Stages 1–5 of the citation-recommendation research (SCEF / PPR + RRF), frozen configs, holdout results; CONDITIONAL GO as an empirical paper. Components are known in literature. | **Not touched.** Kept isolated from product data. Relevant only to Phase 10 via the algorithm contract. |
| Stage 6 source pilot (`thesis/stage6/`) | Another thread is actively querying OpenAlex, Crossref, arXiv, Europe PMC, DataCite, Semantic Scholar for 6 fixed topics. **Semantic Scholar returned 0 bytes for every topic** (unauthenticated). | Not touched. Its `results/` will be reused as provider evidence once written. |
| HF dataset `RasenShuriken1/masterset-embeddings` | Research embeddings (BGE, SPECTER2). | Research only, not product data. |

## 2. Environment and hardware

| Item | Cloud dev container (this session) | Owner's machine |
|---|---|---|
| CPU / RAM / disk | 4 vCPU, 15 GB RAM, no swap, 61 GB free | **Unknown** — device was not reachable during the audit |
| Python / Node | 3.13.18 / 22.23.5 | Unknown |
| Docker | CLI 29.9 present, **no daemon** (Compose cannot run here) | **Windows PC DESKTOP-7838HMA**: Docker 29.9.2 + Compose v5.6.1, Node 20.19.0, git 2.42.0. **Compose stack verified running there 2026-12-14** (phase-6 branch; port 5432 was taken by a local PostgreSQL → `IRA_DB_PORT`) |
| PostgreSQL / Redis | PostgreSQL 16.15 binaries, `redis-server` present | Unknown |
| Browser for screenshots | `google-chrome` present (Playwright can use it) | — |
| Network | Allow-list proxy: PyPI, npm, GitHub, OpenAlex*, Crossref, arXiv, Semantic Scholar reachable; Docker Hub web API blocked | — |

\* OpenAlex calls from the stage 6 pilot succeeded.

Consequence: the cloud container can build and test the frontend prototype (Phase 1) and run Postgres/Redis natively for backend tests. Docker Compose (`infra/compose.yaml`) is still the target for the owner's local install and must be verified on the owner's machine at the Phase 2 gate.

## 3. Verified constraints (details in ARCHITECTURE.md and COMPETITORS.md)

- **OpenAlex** needs a free API key; free budget $1/day: ~1,000 searches/day, singletons free, list+filter $0.0001, PDF content $0.01. Without key: $0.10/day (~100 searches). Data CC0. → Sufficient for a single pilot user at $0.
- **Crossref** public pool 5 req / 1 concurrent; polite pool (with `mailto`) 10 req / 3 concurrent. Needs a contact email in config (owner's choice; not hard-coded).
- **arXiv API** ≤1 request / 3 s, single connection; metadata CC0; **PDFs may not be re-hosted** unless the license allows → link out or user upload.
- **Semantic Scholar** licence is internal, non-commercial; public display requires S2 name + logo + backlink; keyed rate 1 RPS; unauthenticated calls failed in our pilot. → Deferred to V1 behind an owner-supplied key.
- **Licences to avoid:** PyMuPDF (AGPL/commercial), citeproc-js (CPAL/AGPL). Replacements: pypdf (BSD), citeproc-py (BSD) or citation-js (MIT). CSL styles are CC BY-SA 3.0 (attribution required).
- **TypeScript 7.0** is now the npm `latest`; Vue tooling (`vue-tsc`) is not yet confirmed compatible → pin TypeScript 6.0.x until verified.
- **Django 6.1** is latest, but drf-spectacular declares support only up to 6.0 → use **Django 5.2 LTS** (supported to April 2028).

## 4. Blockers and owner inputs

| # | Input needed | Blocking which phase | Safe default if not given |
|---|---|---|---|
| B1 | Approve this audit and Phase 1 scope | Phase 1 | Do nothing (hard gate) |
| B2 | Where code lives: new **private** GitHub repo vs local-only | Phase 1 commit history | Local git + copy in project files; no push |
| B3 | Owner machine specs (OS, RAM, Docker yes/no) | Phase 2 gate (clean install) | Assume 16 GB, Docker Desktop, document both Docker and native paths |
| B4 | OpenAlex API key (free account) | Phase 3 live smoke test | Recorded fixtures + keyless $0.10/day for smoke tests |
| B5 | Contact email for Crossref polite pool | Phase 3 DOI enrichment | Public pool (5 req) |
| B6 | LLM provider + monthly cap, consent to send private text | Phase 6 | No provider; AI features show "not configured"; contract tests only, marked unverified |

## 5. Assumptions

- Single pilot user (owner); private workspaces; no billing/collaboration before V2.
- Local deployment is the first deliverable; no public deployment, no paid services.
- Research budget (≤ $100 total, tracked in RESEARCH_STATUS.md) is separate from product; product spend default $0.

## 6. Gate log

| Date | Phase | Result |
|---|---|---|
| 2026-12-13 | Phase 0 | Audit + docs complete. Approved by owner (decision card), private repo chosen. |
| 2026-12-13 | Phase 1 | Prototype complete; approved by owner (decision card). |
| 2026-12-13 | Phase 2 | Foundation complete; owner approved and asked to continue ("do everything necessary", 00:22 local). |
| 2026-12-13 | Phase 3 | Metadata + search complete, checks pass (see Phase 3 handoff). Continuing to Phase 4. |
| 2026-12-14 | Phase 4 — **MVP-A gate** | Library, notes, import/export complete; find → save → organise → export persists after reload (e2e). Approved by owner (decision card). |
| 2026-12-14 | Phase 5 | PDF reading complete: real PDF read/annotate/reopen, failed and text-less parses visible, cross-user access denied (e2e with a real Celery worker). Approved by owner (decision card: Phase 6 without AI for now). |
| 2026-12-14 | Phase 6 (no AI provider) | Algorithm registry + run log, passage retrieval with page provenance, seed recommendations with swap test; assistant honestly "not configured". Approved by owner (decision card: Phase 7 without AI). |
| 2026-12-14 | Phase 7 — **MVP-B gate** (no AI) | Documents with autosave, conflict handling, versions, citations from the library, APA/IEEE via citeproc-py + official CSL, metadata corrections, Markdown/HTML export. Full flow project → discover → library → read → note → cite → document → export passes e2e. **Stopped for owner approval; MVP not marked complete (AI unverified).** |
| 2026-12-14 | Phase 7 accepted | Owner decision card: "Accept, Phase 8 without AI". |
| 2026-12-14 | Phase 8 (no AI) | Review matrix with screening reasons, typed columns, PDF evidence, CSV export; citation map from OpenAlex edges with filters, list view and saved maps. **Stopped for owner approval.** |
| 2026-12-14 | Phase 8 accepted; B6 decided | Owner: AI via a provider for one month now and before the defence, minimal spend, pay later; build now without a key. |
| 2026-12-14 | B6 (built, AI off) | Grounded assistant with consent, $5 monthly cap, validated citations; fake-provider tests pass. **Live smoke test pending the owner's key.** |

---

# Phase 1 handoff — Design prototype and shell

**Goal:** an isolated frontend prototype that fixes the visual language, navigation and layouts before backend work.

**Implemented** (`frontend/`)
- Tokens as CSS variables (light/dark), Tailwind 4 theme mapping, self-hosted Inter + Source Serif 4, light/dark/system switch persisted in localStorage.
- App shell: skip link, collapsible 248/64 px sidebar, drawer below 1024 px, project context selector, global search, i18n (all UI strings via `en.ts`).
- Components: Button, Badge, Input, Select, Skeleton, EmptyState, ErrorState (with request id + retry), PrototypeBadge, PageHeader, Drawer, ConfirmDialog, Toaster, Tabs and resizable Splitter (reka-ui).
- Screens: Overview (+ empty onboarding), Discover (URL-backed filters, list/table, selection + bulk save, preview drawer, loading/empty/error/partial states, provider budget meter, "missing metadata" badges), Paper details (unknown values shown as *Unknown*), Library (collection tree, status filter, bulk actions, membership-removal vs delete distinction, metadata panel), Reader (3 resizable panes, page/zoom controls, highlight + notes, chat "not configured"), Documents (outline, toolbar, citation chips, IEEE bibliography generated from real fixture metadata, sources/AI panel), Projects (+ archive confirmation), Project detail tabs, Notes, Settings. V1 mockups: Explore, Review matrix (hidden unless `?future`).

**Deviations / decisions:** D-017 (reka-ui instead of shadcn-vue CLI), D-018 (drawer below 1024 px), D-019 (TS 6.0.3 + vue-tsc verified).

**Commands run and actual results** (2026-12-13, cloud container, Node 22.23.5, Chrome via Playwright `channel: chrome`)
| Command | Result |
|---|---|
| `npm run typecheck` (vue-tsc -b) | pass, 0 errors |
| `npm run lint` (eslint) | pass, 0 problems |
| `npm run build` | pass (largest chunk 187 kB, 70 kB gzip) |
| `npm run test` (vitest) | 5/5 pass: theme resolution, author shortening, fixtures carry no invented DOI/venue/citations, library refs valid, i18n label |
| `npx playwright test e2e/shell.spec.ts` | 6/6 pass: deep links after reload on 8 routes show prototype label; skip link + keyboard nav; Discover URL state survives back navigation; theme persists; **axe (WCAG 2.0/2.1/2.2 A+AA) 0 serious/critical violations on 8 routes in light and in dark** |
| `SHOTS=1 npx playwright test e2e/screenshots.spec.ts` | 68 screenshots in `docs/screenshots/phase1/{light,dark}/{1440,1024,768,390}/` |

**Screenshots and reproduction:** `docs/screenshots/phase1/`. Run `cd frontend && npm ci && npm run dev`, open `/app/overview`.

**Security/data/licence checks:** no secrets; no network calls from the app (except arXiv links the user clicks); all new dependencies MIT/ISC/Apache/OFL; fixture papers from the owner's MIT-licensed repo, arXiv metadata CC0.

**Known defects / limits**
- No real PDF rendering or editor yet (placeholders say so, by design).
- At 1024 px and below, Library table scrolls horizontally; a card layout for phones would read better (proposed for Phase 4).
- Global search `/` shortcut shown but not yet bound.
- Overview "real counts only" rule cannot hold until Phase 2; counts are fixture-derived and the page is labelled.
- Manual screen-reader pass (NVDA/VoiceOver) not done; only automated axe + keyboard checks.

**Next phase proposal (Phase 2):** Django 5.2 LTS + DRF + PostgreSQL, users/workspaces/projects, session auth + CSRF, OpenAPI + generated TS client, Compose file, CI (lint/typecheck/tests), remove fixture counts from Overview. Needs: your machine specs / Docker yes-no (B3).

---

# Phase 2 handoff — Foundation and identity

**Goal:** real accounts, private workspaces and projects end to end, reproducible install, CI.

**Implemented**
- `backend/`: Django 5.2.20 + DRF 3.18 + drf-spectacular (OpenAPI 3.1 at `/api/v1/schema`), PostgreSQL. Custom `User` (UUID, email login), one `Workspace` per user created atomically at registration, `Project` (title/question/description, active/archived). Session auth + CSRF on every unsafe request including anonymous register/login; login throttling; consistent error envelope with request ids; JSON logs carrying the request id; `/health/live`, `/health/ready`.
- Authorization: service layer scopes every query to `request.user.workspace`; foreign or malformed ids → 404 identical to missing ids. No DELETE for projects (D-023).
- `frontend/`: typed client generated from the OpenAPI schema (`openapi-typescript` + `openapi-fetch`) with CSRF middleware; `/login`, `/register`; route guard with safe `next` redirect (internal paths only); real Overview (no fixture counts), Projects list (active/archived tabs, pagination, archive confirmation, restore), Project detail (edit, archive/restore, tabs for later phases say when they arrive), real project selector, user menu with sign-out.
- Infra: `infra/compose.yaml` (pgvector/pg17 + backend, ports bound to 127.0.0.1), `backend/Dockerfile` (non-root, gunicorn), `.env.example`, `.github/workflows/ci.yml` (ruff, migrations check, pytest, pip-audit; eslint, vue-tsc, vitest, build, npm audit; Playwright e2e against Postgres).

**Commands run and actual results** (2026-12-13, cloud container, PostgreSQL 16.15 native, Python 3.13.18, Node 22.23.5)
| Command | Result |
|---|---|
| `pytest` (backend) | **24/24 pass**: register/login/logout, CSRF required for anonymous and authenticated POSTs, duplicate email + weak password rejected, identical error for wrong password vs unknown email, throttling (429), request-id echo/generation, readiness, OpenAPI served, project CRUD/validation/read-only status/archive-restore idempotency/no DELETE/404 on unknown and malformed ids/pagination, **isolation matrix: user B gets 404 on GET/PATCH/archive/restore of A's project and sees none in either list** |
| `ruff check` / `ruff format --check` | pass |
| `manage.py makemigrations --check` | no changes |
| Fresh database: `migrate` on empty `ira_fresh` + gunicorn with `DJANGO_DEBUG=0` | migrations apply; `/health/ready` ok; cookies `Secure; SameSite=Lax`; `X-Frame-Options: DENY`, `nosniff` |
| `pip-audit -r requirements.txt` / `npm audit --omit=dev` | 0 known vulnerabilities / 0 vulnerabilities |
| `vue-tsc -b`, `eslint`, `vitest` | pass, pass, 5/5 |
| Playwright e2e against real Django + Postgres | **9/9 pass**: register → empty overview → create project → reload deep link → archive (confirm) → archived tab → restore → sign out → protected link redirects to login → sign in returns to the same page; generic login error; **user B opening A's project URL sees "Project not found"**; prototype screens still labelled; keyboard + skip link; URL state; theme; **axe 0 serious/critical in light and dark** |
| Screenshots | `docs/screenshots/phase2/` (app at 4 widths × 2 themes, login/register) |

**Not verified (owner machine needed):** `docker compose -f infra/compose.yaml up` — this container has no Docker daemon, and the CI workflow has not run on GitHub yet (it runs on the first push/PR to `main`).

**Fresh install (owner machine)**
```bash
cp .env.example .env            # set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose -f infra/compose.yaml --env-file .env up --build -d
cd frontend && npm ci && npm run dev    # http://localhost:5173 → Create account
```
Without Docker: PostgreSQL 16+, `python -m venv .venv && pip install -r backend/requirements-dev.txt`, `python manage.py migrate && python manage.py runserver`, then `npm run dev`.

**Known defects / limits**
- With `DJANGO_DEBUG=0` cookies are `Secure`, so plain-HTTP localhost login needs `DJANGO_DEBUG=1` (the `.env.example` default) or TLS. Production deployment is out of scope until Phase 11.
- No password reset or email verification yet (no mail provider; D-020).
- The "Not Found" warning line from Django's request logger is emitted after the request-id context ends and shows `request_id: "-"`; the response header and error body do carry the id.
- Discover, Library, Reader, Documents, Notes remain labelled prototypes until Phases 3–7.

**Next phase proposal (Phase 3 — metadata and search):** canonical Paper/Identifier/Author/SourceRecord models with DOI normalization and exact-id dedup; OpenAlex adapter (budget meter, cache, timeouts, backoff) with recorded-fixture contract tests; local JSONL/CSV corpus import of your 20,000 arXiv records with PostgreSQL FTS; real Discover and Paper Details. Needs: **free OpenAlex API key** (B4) for the live smoke test; optional Crossref contact email (B5).

---

# Phase 3 handoff — Scientific metadata and search

**Goal:** real literature search without any LLM; no invented results.

**Implemented**
- `apps/papers`: canonical `Paper` (generated `tsvector`, title weight A, abstract B, GIN index), `PaperIdentifier` (unique scheme+value; DOI/arXiv/OpenAlex/PMID normalized), `Authorship`, `PaperSourceRecord` (raw provider record, licence, retrieved_at), `Corpus`, `ProviderUsage` (daily spend), `ProviderCacheEntry` (24 h), private `SearchRun`.
- Dedup: exact identifiers only (OpenAlex → DOI → arXiv → PMID); existing fields never overwritten except citation counts; identifiers owned by another paper are not merged (logged).
- OpenAlex adapter (`httpx`, 10 s timeout, ≤3 attempts with backoff, honours `Retry-After` up to 5 s, no redirects, httpx URL logging silenced so the key never reaches logs), spend metered from `meta.cost_usd`, cap checked *before* calling.
- Local corpus: `manage.py import_corpus` for the owner's JSONL and the plan's CSV; validation with skip reasons; idempotent by file hash. **Imported both owner corpora: 20,000 papers** (`may2026`, `y2020_2024`), 0 skipped; ~1.5 min per 10k on the cloud container.
- API: `GET /api/v1/papers/search`, `GET /api/v1/papers/{id}` (schemas in API.md).
- Frontend: Discover is now real (OpenAlex / local switch, year range, type, OA, sort, list/table, pagination, URL-backed state, preview drawer, budget meter, cached badge, provider/budget/rate-limit errors with request id and retry, idle and no-result guidance, "missing metadata" badges). Paper Details real (identifiers with links, provenance with licence and retrieval date, unknowns shown as *Unknown*).

**Commands run and actual results** (2026-12-13)
| Command | Result |
|---|---|
| `pytest` | **53 passed, 1 skipped (live test, opt-in)**: identifier normalization; OpenAlex param mapping; recorded-fixture contract test (mapping, ids, cost, SearchRun, cache hit = no call/no cost); budget exhaustion blocks the call; 429×3 → 503, 5xx×3 → 502, HTML/JSON-shape/403 → 502 with bounded attempts and no spend recorded; retry-then-success; network timeout; **API key sent but absent from logs**; validation; login required; corpus import validation + idempotency + CSV schema; **OpenAlex result merges into imported arXiv paper**; conflicting DOI not merged; local FTS ranking/filters/date sort; local search excludes non-corpus papers; detail + 404 |
| `IRA_LIVE=1 pytest tests/test_live.py` | **pass**: live keyless OpenAlex search, 73,334 hits, cost $0.001 |
| FTS latency on 20k corpus (cloud container) | 7–83 ms per query (count + top-25) |
| `ruff`, `vue-tsc`, `eslint` | pass |
| Playwright e2e (real Django + Postgres, OpenAlex pointed at a dead port) | **11/11 pass**: local search → table view → detail with provenance → reload → back restores URL state; no-result guidance; **provider outage shows error with request id and retry**; all Phase 2 flows; axe light/dark |
| Screenshots with **live** OpenAlex | `docs/screenshots/phase3/` (search "citation recommendation graph": 109,414 hits) |

Real OpenAlex spend tonight: **$0.004 of the $0.10 keyless daily budget** (meter value).

**Known limits**
- OpenAlex withholds abstracts for some publishers; shown as "No abstract provided by the source".
- Crossref DOI enrichment and the arXiv API adapter are not built yet (plan: after validation; not needed for MVP-A).
- Search runs are recorded but there is no UI for search history yet.
- `p95 ≤ 2 s on 10k corpus with 5 users` not benchmarked formally; single-user timings above.


---

# Phase 4 handoff — Library, notes, BibTeX/RIS (MVP-A gate)

**Goal:** find → save → organise → export, persisted after reload, with no prototype data on these screens.

**Implemented**
- Backend `apps/library`: library items (status to read / reading / read), nested collections (cycle check, delete keeps papers), case-insensitive tags, project ↔ paper links, notes (≤20,000 chars, plain text), import batches; summary endpoint; `library_item_id` on search and paper details. Exact schemas in `docs/API.md` (Phase 4 section).
- Import in two steps: preview (statuses new / already in library / duplicate in file / error) → commit with optional target collection and project. Parsing BibTeX (bibtexparser 2.1, MIT, LaTeX accents decoded), RIS (rispy 0.10, MIT), CSV. Matching by exact DOI / arXiv id, then normalised title + year; no fuzzy merge.
- Unmatched imported entries become **private papers** visible only to that workspace and never touch shared metadata (D-029).
- Export BibTeX / RIS / CSV for the whole library, a collection, a tag, a project or selected items; our own writer with escaping, unique citation keys, CSV formula-injection protection (D-030).
- Frontend: Save / "In library" on Discover rows, preview drawer and Paper details (saves into the selected project context); bulk save; real Library page (collection tree, tags, search, status filter, sort, pagination, bulk status/collection/project/tag/remove/export/delete with confirmation, side panel with status, tags, collections, projects, notes); import drawer with preview; Notes page; project Sources and Notes tabs; Overview library counts and reading queue from the API. Opening an active project makes it the working context.
- Still prototypes (labelled): Reader (Phase 5), Documents (Phase 7), fixture paper pages `/app/papers/p01…`.

**Commands run and actual results** (2026-12-13/14, cloud container, PostgreSQL 16.15, Python 3.13.18, Node 22)
| Command | Result |
|---|---|
| `pytest` (backend) | **101 passed, 1 skipped** (live OpenAlex test, needs `IRA_LIVE=1`). New: 48 library tests — idempotent save, bulk actions, collection cycle/delete, notes, BibTeX/RIS/CSV parsing, export escaping, **BibTeX and RIS round-trip**, CSV injection, import preview/commit/re-import duplicates, **23-case isolation matrix (another user's item, collection, tag, note, import, project → 404, including ids hidden in bodies and filters)**, private imported paper invisible to others |
| `ruff check`, `ruff format --check`, `makemigrations --check` | pass, pass, no changes |
| `spectacular --validate --fail-on-warn` | pass (OpenAPI 3.1, 0 warnings) |
| Fresh database `migrate` (`ira_fresh4`) | all migrations apply |
| `pip-audit -r requirements.txt` / `npm audit --omit=dev` | 0 known vulnerabilities / 0 vulnerabilities |
| `vue-tsc -b`, `eslint`, `vitest`, `vite build` | pass, pass, 5/5, pass |
| Playwright e2e against real Django + Postgres | **14 passed** (10 screenshot jobs skipped without `SHOTS`). New: **find → save into project → bulk save → collection → bulk status → tag + note → reload (state and open item restored from URL) → tag filter → BibTeX download (3 entries, arXiv fields) → project Sources (3) → Notes page → Overview count**; BibTeX import preview (1 new, 1 duplicate in file, 1 error) → commit → re-import shows "Already in library"; another user opening an item URL sees an empty library; **axe 0 serious/critical** on the populated library with panel and on the import preview, plus all core routes in light and dark |
| `SHOTS=1 SHOTS_DIR=phase4` | 60 screenshots in `docs/screenshots/phase4/{light,dark}/{1440,1024,390}/` |

**Not verified:** Docker Compose (no Docker daemon in the container); GitHub Actions CI has not run on GitHub yet.

**Known limits / next improvements**
- Imported entries are not yet resolved through OpenAlex (free singleton lookups); unmatched entries stay private records (D-029).
- Library search is a substring filter on title, author and venue, not full-text over abstracts.
- No undo for bulk delete (a confirmation dialog is shown). No drag and drop between collections.
- Notes are plain text (rendered as text, never HTML); rich text arrives with the editor in Phase 7.

## MVP-A gate report
| Gate criterion (ROADMAP) | Evidence |
|---|---|
| Real search without LLM, no invented results | Phase 3: OpenAlex live + 20,000-paper local corpus, provider errors visible |
| find → save → organise → export persists after reload | e2e `library.spec.ts` first test, run 3 times in a row green |
| Private data isolated between users | backend isolation matrices (projects, papers, library) + 2 cross-user e2e tests |
| Import with duplicate detection | backend + e2e import tests |
| No prototype data on MVP-A screens | Overview, Projects, Discover, Paper details (real ids), Library, Notes all read the API; remaining prototypes carry the Prototype badge |

**Owner inputs still open:** B3 machine specs / Docker (to verify Compose), B4 optional OpenAlex key, B5 optional Crossref email, B6 LLM provider for Phase 6.


---

# Phase 5 handoff — PDF reading

**Gate:** real PDF read / annotate / reopen; failed parse visible; cross-user file access denied.

**Implemented**
- Backend `apps/files`: upload to a library item (≤ 50 MB, `.pdf`, `%PDF-` header, pypdf must open it; password-protected rejected), SHA-256 content-addressed private storage outside any served directory, idempotent re-upload, authorised streaming (`private, no-store`, `CSP: sandbox`, `nosniff`), delete (bytes removed with the last reference). Exact schemas in `docs/API.md`.
- Celery worker (Redis broker only) parses after commit with pypdf 7.3.1: page-aware ~1,200-character chunks with page and character offsets and parser version (the provenance Phase 6 needs). Statuses queued → processing → ready / no_text / failed; automatic retry on DB/IO errors, manual retry endpoint. **Scans are reported as "No text layer — OCR is not available"; no OCR is attempted.** Pages without text in an otherwise readable PDF are counted and shown.
- Search over extracted text (per-passage, with page and snippet). Highlights (page, normalised rectangles, quote, 4 colours, comment).
- Frontend: Attach PDF on the library side panel and Paper details (status polled until parsed, errors shown inline); real Reader with PDF.js 6.5 (lazy-loaded chunk): canvas + selectable text layer per page, rendered on demand while scrolling, page input/prev/next, zoom and fit-to-width (automatic on narrow screens), find (jumps to the first page, marks matching lines), select text → Highlight (button or H), highlight list with colour and comment, paper notes tab, parse-status banner with retry; the page number is kept in the URL. The Phase 1 reader mockup is removed.
- Compose gains `redis` and `worker` services and a `files` volume; CI e2e job gains a Redis service and runs the whole Playwright suite.

**Commands run and actual results** (2026-12-14, cloud container: PostgreSQL 16.15, Redis 7, Python 3.13.18, Node 22, Chrome)
| Command | Result |
|---|---|
| `pytest` | **129 passed, 1 skipped** (live OpenAlex). New 28: extraction of text / scan / encrypted / non-PDF, chunk boundaries cover pages without gaps, upload → parse → serve with exact bytes and headers, content-addressed storage, idempotent re-upload, `no_text` for the scan, 3 upload rejections + size limit, parser crash → `failed` with reason → retry → `ready`, search snippets, delete removes bytes, highlight CRUD and validation, **11-case cross-user isolation (meta, content, search, highlights, reparse, delete, upload target) + anonymous denied** |
| `ruff`, `makemigrations --check`, `spectacular --validate --fail-on-warn`, fresh-DB `migrate` | pass |
| `pip-audit` / `npm audit --omit=dev` | 0 / 0 vulnerabilities (new: celery 5.7.0, redis 8.2.0, pypdf 7.3.1, cryptography 51.0.1, pdfjs-dist 6.5.438) |
| `vue-tsc`, `eslint`, `vitest`, `vite build` | pass, pass, 5/5, pass (pdf.js only in the Reader chunk) |
| Playwright against real Django + Postgres + **a real Celery worker** | **17 passed**. New: upload synthetic PDF → "Text ready" from the worker → reader shows 3 pages, canvas actually drawn, zoom, find (6 passages), select text on page 2 → highlight → comment → colour → axe 0 serious/critical → **reopen: highlight, comment and colour persist and are drawn on page 2**; non-PDF rejected with message, scan → "No text layer" + banner, still readable, find disabled; **second user gets "PDF not found" and 404 on the content URL** |
| `SHOTS=1 SHOTS_DIR=phase5` | 24 screenshots in `docs/screenshots/phase5/` (highlights made by real text selection) |

**Not verified:** Docker Compose (no Docker daemon here), GitHub Actions (not run yet), very large or complex real-world PDFs (tests use synthetic PDFs generated by `backend/tests/fixtures/pdfs/make_pdfs.py`; please try a few of your own papers).

**Known limits:** no OCR; find marks whole text lines, not exact characters; highlights cannot span two pages; no thumbnails/outline panel yet; one worker process in e2e.

**Owner inputs still open:** B3 machine/Docker, B4 OpenAlex key (optional), B5 Crossref email (optional), **B6 LLM provider + monthly cap + consent — needed for Phase 6 (grounded assistant)**; without it Phase 6 can build retrieval and the recommendation baseline but must mark AI answers as unverified.


---

# Phase 6 handoff — Algorithm layer and assistant (without an AI provider)

**Owner decision:** start Phase 6 without AI (D-032). Generated answers are therefore **not implemented and not claimed**; the master-plan gate item "real provider smoke test" is explicitly **unverified** until a provider, cap and consent are given (B6).

**Implemented**
- `apps/algorithms`: typed, versioned contracts (`PassageQuery/Passage`, `RecommendationRequest/RecommendedPaper`), a registry keyed by (capability, id) with the default chosen in settings (`IRA_RETRIEVAL_ALGORITHM`, `IRA_RECOMMENDATION_ALGORITHM`), and an `AlgorithmRun` log for every call (id, version, contract version, params, corpus snapshot, result count, latency, error — also on failure).
- Retrieval `pg-fts-passages` v1: PostgreSQL FTS (`ts_rank_cd`, english) over your PDF chunks (new GIN index) and the abstracts of your saved papers; scope = whole library / project / one item; each PDF passage carries file, page and character span. Never crosses workspaces.
- Recommendation `lexical-seed` v1: weighted seed terms (title ×2, abstract, stopwords removed) → OR query over the local corpus, `ts_rank`, `(score desc, id asc)`; excludes everything already in your library; returns the shared terms as reasons. `recency` v1 is a second registered algorithm used to prove that swapping needs no API/UI change.
- `GET /assistant/status` → not configured. Frontend: new **Assistant** page (evidence finder: passages with highlighted terms, "PDF · page N", "Open at page N" into the reader), **Related** tab in projects, **Related papers** in the library side panel with Save buttons. No screen implies AI output.
- Embeddings/pgvector **deferred** (no `vector` extension in the local PostgreSQL; model benchmark needs your machine, B3).

**Commands run and actual results** (2026-12-14)
| Command | Result |
|---|---|
| `pytest` | **140 passed, 1 skipped**. New 11: registry/defaults, assistant not configured, PDF passages with exact chunk provenance + deterministic order + run log, abstracts + item/project scope, **no cross-workspace passages, foreign scope ids 404**, stopword/term determinism, recommendations exclude library + seeds, sorted, reasons, repeatable, run log with corpus snapshot, **swap to `recency` with identical response shape**, unknown algorithm 400, default from settings, project seeds / empty project 400 / foreign 404, failed run logged |
| `ruff`, `makemigrations --check`, `spectacular --validate --fail-on-warn` | pass |
| `vue-tsc`, `eslint`, `vitest` | pass, pass, **7/7** (new: safe term marking) |
| Playwright (real Django + Postgres + Celery worker) | **19 passed** on the final full run. New: attach PDF → Assistant shows "not configured", finds PDF passages with page and marked terms → "Open at page" opens the reader; no-match state; project Related → save one → next run has 2 seeds and excludes it; library panel shows 5 related papers. Axe check now includes `/app/assistant`. One earlier full run had a single failure in the older project flow test that did not reproduce in 4 further full/parallel runs; recorded as a possible flake to watch in CI. |
| `SHOTS=1 SHOTS_DIR=phase6` | 12 screenshots in `docs/screenshots/phase6/` |

**Not measured:** retrieval/recommendation quality (no labelled evaluation set yet; no score is shown as "accuracy"). **Not verified:** Docker Compose, GitHub CI, any LLM provider.

**Next (needs owner input):** B6 — provider (e.g. Claude API), monthly cap and consent to send passages, to build grounded answers with citation validation on top of this retrieval; or continue to Phase 7 (writing workspace) without AI.


---

# Phase 7 handoff — Writing workspace (MVP-B gate, without AI)

**Owner decision:** Phase 7 without AI suggestions. The editor has no AI controls. The master-plan rule applies: **the MVP is not marked complete**, because the required AI live integration (B6) is unverified.

**Implemented**
- `apps/documents`: `Document` (project-scoped, ProseMirror JSON, `revision`, style, word/citation counts), `Snapshot` (manual / auto / before_restore / conflict), `DocumentCitation` (derived index of cited items; keeps deleted sources as missing), `CitationMetadata` (per-workspace corrections). Endpoints exactly as in `docs/API.md` (Phase 7).
- **Content safety:** content is stored as JSON, never HTML. Every save is validated against a fixed node/mark allow-list (links only http/https/mailto, heading 1–3, 2 MB, depth 40, ≤ 2,000 citations, unique citation ids, items must be the workspace's own). Export builds HTML from escaped text, then `nh3` allow-list, plus a CSP meta; Markdown escapes all special characters.
- **Autosave and conflicts:** every save is a compare-and-set on `revision` (row lock). A stale save gets `409 revision_conflict` and writes nothing. The editor shows the conflict and offers *Load their version* or *Keep my version*; keeping mine first stores their version as a `conflict` snapshot, so nothing is lost. Offline/5xx → "Offline, will retry" with backoff, edits kept; a rejected save stops autosave with the reason and a Retry button. Autosnapshot at most every 10 minutes (50 kept); manual versions with labels; restore snapshots the current text first.
- **Citations:** inline atomic TipTap node holding only `{id, items: [{item_id, locator}]}`; ids made unique again after copy-paste. Picker searches the project or the whole library, several sources per citation, page locator. Labels and the reference list come from the server: **citeproc-py 0.13.1** (BSD) with the official, unmodified `apa.csl` (APA 7th) and `ieee.csl` (CC BY-SA 3.0, attribution in `backend/apps/documents/csl/README.md`). Deleted sources stay in the text as red "missing source" citations and are listed; they never vanish silently. Citing an item links it to the document's project (D-033).
- **Metadata correction:** "Fix citation details" edits type, title, authors (Family, Given), year, journal, volume, issue, pages, publisher, DOI, URL for your library only; the shared paper record is unchanged; "Reset to paper record".
- **Export:** Markdown and standalone HTML (`?style=` APA or IEEE), title as the only level-1 heading.
- **UI:** `/app/documents` (all documents), project **Documents** tab (replaces "Arrives in Phase 7"), editor with outline, toolbar (text style, bold/italic/strike, lists, quote, link, undo/redo), save status, style switch, versions drawer with preview, sources panel (drawer below 1280 px), Ctrl+S, Ctrl+Alt+C. The old static Documents prototype is removed.
- Infra: `IRA_DB_PORT` in `.env` for hosts where 5432 is taken (found on the owner's PC).

**Commands run and actual results** (2026-12-14)
| Command | Result |
|---|---|
| `pytest` | **165 passed, 1 skipped** (live OpenAlex). New 25: content allow-list (6 rejections + attr stripping + duplicate ids + depth), escaping in HTML/Markdown, CRUD, **cross-workspace 404 on every document/snapshot/bibliography/export/metadata URL**, cannot cite another workspace's item, archived project, compare-and-set + 409 writes nothing, keep-mine stores theirs, auto-snapshot cadence, manual snapshot + restore + 409, invalid content rejected, linkage to project, **APA and IEEE in-text + reference text**, deleted source → missing (autosave still works), metadata correction private per workspace + validation, export Markdown/HTML (XSS payload neutralised), delete cascades |
| `ruff`, `makemigrations --check`, `spectacular --validate --fail-on-warn`, fresh-DB `migrate` | pass |
| `pip-audit` | 0 vulnerabilities (new: citeproc-py 0.13.1, nh3 0.3.8) |
| `npm audit --omit=dev` / full | 0 / **5 moderate in dev-only tooling** (`@vue/test-utils` → js-beautify → editorconfig/glob → minimatch; new advisories). Not shipped to the browser; the only fix is a breaking downgrade, left for review |
| `vue-tsc`, `eslint`, `vitest`, `vite build` | pass, pass, **13/13** (new 6: autosave debounce, conflict + keep mine, discard theirs, offline retry, validation stop + retry, edits during a save), pass |
| Playwright (real Django + Postgres + Celery worker) | **21 passed** (full run). New: **MVP-B flow** — project → discover (local) → save 2 papers → attach PDF → worker "Text ready" → reader 3 pages → project note → new document → heading + text → one citation with 2 sources and page 4 → APA label + 2 references → IEEE switch → reload persists → Markdown export has text, citation and references → save version → edit → restore → axe 0 violations; **two tabs**: conflict banner → keep mine → other tab sees it, theirs kept as a version |
| `SHOTS=1 SHOTS_DIR=phase7` | 36 screenshots in `docs/screenshots/phase7/` (1440/1024/390, light/dark): document, citation picker, IEEE references, versions, fix metadata, conflict, project documents |
| Docker Compose on the owner's Windows PC | **Verified** (phase-6 branch): db, redis, backend, worker healthy; app at http://localhost:5173 |

**Known limits:** no DOCX/LaTeX export (Phase 9); no tables, images or footnotes in the editor; citeproc-py does not support every CSL feature (e.g. some disambiguation edge cases) — APA/IEEE output was checked on test records, not against a style manual; author names from providers are split heuristically (last word = family name, lowercase particles kept) and can be fixed per item; no real-time co-editing (conflicts are resolved, not merged); editor chunk is 439 kB (139 kB gzip), lazy-loaded.

---

# MVP-B gate report

| Gate item | Status |
|---|---|
| project → discover → library → read → note → cite → document flow | **Pass** (one e2e test, real backend, real worker) |
| Document reload, citation integrity, conflict handling | **Pass** (reload test, missing-source test, two-tab conflict test) |
| APA/IEEE with vetted CSL tooling | **Pass** (citeproc-py + official styles; licences recorded) |
| Sanitised export | **Pass** (XSS payload test on HTML; Markdown escaping) |
| AI rewrite/outline suggestions | **Not built** (owner decision; requires grounded assistant) |
| Required AI live integration | **Unverified** → **MVP not complete** |

**Owner inputs still open:** **B6** LLM provider + monthly cap + consent (needed to finish the MVP), B4 OpenAlex key (optional), B5 Crossref email (optional).

---

# Phase 8 handoff — Literature review and exploration (without AI)

**Owner decision:** "Accept, Phase 8 without AI". Nothing here calls an AI model. Each part below is gated on its own; the MVP stays **not complete** (B6).

**Implemented**
- **Review matrix** (`apps/reviews`, `/app/reviews`, project **Reviews** tab): a review has a question, criteria and its own list of exclusion reasons. Add papers from the project or the library. Screen each paper as To screen / Included / Maybe / Excluded; **excluding needs a reason**. Counts and "excluded because" totals at the top; filter by decision or title; note per paper.
  - Typed columns: text, number (comma or dot), choice. A column's type cannot change once it has values (`column_in_use`); a reason in use cannot be removed (`reason_in_use`).
  - **Evidence:** a cell can hold a quote and page from that paper's own parsed PDF, found with the Phase 6 passage search. The page must exist and the file must belong to that item.
  - CSV export: bibliographic fields, decision, reason, note, then each column and its evidence (`p. N: "quote"`). Formula-injection-safe.
- **Citation map** (`apps/graphs`, `/app/explore`): pick a seed paper from your library, direction (references, citing papers, both) and 10–50 papers per side (most cited). Three OpenAlex calls, metered against the daily budget and cached 24 h; edges stored only as OpenAlex reports them (D-036). Deterministic radial layout: references left, citing papers right, size by citation count, filled = in your library. Filters (relation, years, min. citations, only in library), keyboard-reachable nodes, details panel with "Save to library", list view, provenance line ("Showing 10 of 44 references"), save and reopen maps without a provider call. Private imported papers are refused before any call.
- Explore and Review prototype mockups removed; both are in the main navigation.
- **Fixed during Phase 8:** (1) the map always centres on the picked paper, even if OpenAlex's id is already attached to another local record; (2) errors with a specific code had an empty message (D-038), which hid e.g. "OpenAlex does not know this paper"; (3) the map was `role="img"`, which hid its node buttons from screen readers (axe `nested-interactive`), now `role="group"`.
- Test fixtures: `openalex_graph_dpr.json` (real OpenAlex response for DPR, recorded 2026-12-14, CC0, trimmed), `corpus_graph_seed.jsonl` (the DPR record for e2e), `fake_openalex.py` (local stand-in; answers only for DPR, never rewrites records; keyword search 503).
- Dev dependency: pytest 8.4.2 → **9.0.3** (PYSEC-2026-1845).

**Commands run and actual results** (2026-12-14)
| Command | Result |
|---|---|
| `pytest` | **179 passed, 1 skipped** (live OpenAlex). New 14: reviews (CRUD and isolation, exclusion needs a reason, columns and `column_in_use`, number/choice validation, evidence must be the item's own ready PDF and a real page, empty cell deletes, CSV with formula escaping); graphs (real recorded edges + provenance, cache and no duplicate edges, direction, a private seed never calls the provider and returns a readable message, budget → 429, saved snapshot isolated per user, seed is always the picked paper) |
| `ruff`, `ruff format --check`, `makemigrations --check`, `spectacular --validate --fail-on-warn` | pass |
| `pip-audit` | 0 vulnerabilities (after the pytest upgrade) |
| `npm audit --omit=dev` / full | 0 / 5 moderate in dev-only tooling (unchanged from Phase 7) |
| `vue-tsc`, `eslint`, `vitest`, `vite build` | pass, pass, **15/15** (new 2: graph filters, deterministic layout), pass |
| Playwright (real Django + Postgres + Celery worker + local fake OpenAlex) | **23 passed** (full run, clean database). New: **review** — create from project, exclude with reason, include, choice + number columns ("high" rejected, "0,79" → 0.79), evidence from the PDF, reload persists, CSV lines checked, filter, axe 0; **citation map** — unknown paper shows "OpenAlex does not know this paper", DPR map with 20 papers, filters, details → save to library, list view 11 rows, save map, reload, reopen, axe 0 |
| `SHOTS=1 SHOTS_DIR=phase8` | 30 screenshots in `docs/screenshots/phase8/` (1440/1024/390, light/dark): review matrix, add column, explore empty, citation map, list |

**Known limits:** no automatic extraction or AI screening (needs B6); no topic modelling or corpus analytics (deferred: there is not enough data in a personal library to make topic clusters meaningful, and the master plan requires validation first); no literature monitoring or planner (they need opt-in, quotas and scheduled jobs: not built); citation maps cover one seed and its direct neighbours only, capped at 50 per side and the most-cited first, so recent papers with few citations can be missing; map quality depends on OpenAlex reference lists (gaps in OpenAlex show as missing edges); no PRISMA diagram export (counts are there); the screenshots and e2e use one recorded OpenAlex neighbourhood (DPR), live OpenAlex is checked only by the skipped live test.

# Phase 8 gate report

| Gate item | Status |
|---|---|
| Review matrix: screening with reasons, typed extraction, evidence linked to a PDF page, CSV export | **Pass** (backend tests + e2e with reload) |
| Citation map from real provider edges, with provenance and saved maps | **Pass** (recorded real OpenAlex data; live call path covered by the skipped live test) |
| Corpus analytics / topic modelling | **Not built** (insufficient data; not validated) |
| Monitoring / planner | **Not built** |
| Automatic extraction, AI screening | **Not built** (needs B6) |
| Required AI live integration | **Unverified** → **MVP not complete** |

**Owner inputs still open:** **B6** LLM provider + monthly cap + consent (needed to finish the MVP), B4 OpenAlex key (optional), B5 Crossref email (optional).

---

# B6 handoff — Grounded assistant (built; AI off until the owner adds a key)

**Owner decision (2026-12-14):** use an AI provider for one month now and again before the thesis defence, only for demonstrations, at minimal cost; build it now, pay later. Provider: Claude API (D-039).

**Implemented**
- `apps/assistant`: consent, conversations, questions with stored sources, answer sentences, model, prompt version, tokens, cost and request id. Endpoints exactly as in `docs/API.md` (B6).
- **Off by default.** Without `IRA_AI_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` the status says so and asking returns `409 assistant_not_configured`; nothing is called. The key lives only in the server environment and never appears in the API.
- **Consent** per workspace before any text is sent, with a disclosure (what is sent, to whom, retention per Anthropic's terms); revocable.
- **Spend cap:** `IRA_AI_MONTHLY_CAP_USD` (default $5) for the installation. Before each call the worst case (estimated input + full output cap) is reserved under a database lock; over the cap → `429 budget_exhausted` with the numbers. Actual cost replaces the reservation; billed-but-unusable responses (cut off, malformed) are still counted.
- **Grounding:** up to 8 passages from the chosen scope (selected papers, the conversation's project, or the whole library; never wider). Passages go in escaped `<source>` tags with an instruction to ignore instructions inside them. JSON-schema output; every cited id is checked against the passages sent; unknown ids are dropped and the sentence is marked "No source". No passages → "not enough evidence" without calling the provider (cost $0). Refusals and provider errors are shown as such.
- **UI:** Assistant page has two tabs. *Ask*: consent card, conversations (scope chosen when created, named after the first question), answers with source chips that open the passage and "Open at page N" in the reader, cost per answer, monthly spend. *Find passages*: the Phase 6 evidence finder, unchanged, works without AI and is the default tab while AI is off.
- `.env.example` documents the settings.

**How to switch on (owner, when needed)**
1. Create an account at platform.claude.com (separate from a claude.ai subscription), add prepaid credit, and set a spend limit there too.
2. Create an API key. Put it only in the server `.env`: `IRA_AI_PROVIDER=anthropic` and `ANTHROPIC_API_KEY=…`. Optional: `IRA_AI_MODEL` (default `claude-opus-5-5`; `claude-sonnet-5-5` or `claude-haiku-5-5` are cheaper), `IRA_AI_MONTHLY_CAP_USD`.
3. Restart the backend (`docker compose … up -d`). Then one question in the app is the live smoke test; after it passes, the MVP gate can be closed.
To switch off again, empty `IRA_AI_PROVIDER` and restart. Estimated cost per question (8 passages, short answer): about $0.05 on Opus 5.5, $0.02–0.03 on Sonnet 5.5, $0.001 on Haiku 5.5 (prices as of 2026-11; check before buying).

**Commands run and actual results** (2026-12-14)
| Command | Result |
|---|---|
| `pytest` | **190 passed, 1 skipped** (live OpenAlex). New 12 assistant tests, all with a fake provider: off by default and no call; key missing / unknown price → not configured, key never in the API; consent required and revocable; answer with source validation (unknown id dropped, sentence flagged) and exact cost; sources escaped so a passage cannot close its tag; no passages → no call; model says insufficient; scope never wider than asked, outside-project paper refused, cross-user 404; monthly cap blocks before the call; provider error, billed cut-off and refusal are visible and release the reservation; conversation CRUD isolation; the real Anthropic adapter's request shape (model, effort, JSON schema, fallbacks, no sampling params) against a stand-in client |
| `ruff`, `ruff format --check`, `makemigrations --check`, `spectacular --validate --fail-on-warn` | pass |
| `pip-audit -r requirements.txt` | 0 vulnerabilities (new: anthropic 2.20.0) |
| `vue-tsc`, `eslint`, `vitest` | pass, pass, 15/15 |
| Playwright | **23 passed** (full run). The assistant e2e runs the real SDK adapter over HTTP against a local stand-in for the Messages API (no key, no spend, fixed text "Test provider answer…"): consent → question → cited PDF passage → reload → open at page; evidence finder still works |
| `SHOTS=1 SHOTS_DIR=phase-b6` | 8 screenshots (consent, answer; 1440/390; light/dark). They show the test stand-in's fixed answer and the e2e cap of $1000, not real output |

**Known limits:** **live integration unverified** (no key yet) → MVP not complete; no streaming or cancel (each answer arrives in one piece; response time not measured without a key); no follow-up context (each question is answered on its own, history is shown but not sent); selecting individual papers is in the API but not yet in the UI; PDF and abstract passages are ranked by full-text search, not embeddings, so a question phrased very differently from the paper can miss evidence; the answer quality has not been evaluated.

# Paper-2 recommender connected (2026-12-16)

- `text-graph-ppr` v1 is registered next to `lexical-seed` (default) and `recency`. Project → Related tab → Method "Text + citation graph (paper 2 model)" shows the badge **Paper 2 model connected**. Details and deviations: D-041; API: API.md "Paper-2 recommender".
- Checks run: backend 208 tests passed, 1 skipped (incl. 18 for this method: hand-checked PPR/RRF/λ/BM25, lr-loo and lr-all formulas, features, recorded real OpenAlex neighbourhood, determinism, library exclusion, private papers not sent, 429 budget, isolation, real bge model); ruff, schema validation; vue-tsc, eslint, Vitest 15 passed; Playwright 24 passed (38 screenshot specs skipped), including a new browser test of this method.
- Live timing (real OpenAlex, this container, 4 CPU threads, paper-2 abstract as project text):
  - Project A, n = 5 seeds: 576 nodes, 4,553 edges, 571 candidates, 13 OpenAlex calls ($0.0019). Fully cold 50.9 s (embedding cache empty, 2 threads); OpenAlex cached but embeddings cold 25.9 s (4 threads); warm 0.48 s median, 0.50 s p90 (6 runs); new process with database embedding cache 0.88 s.
  - Project B, n = 3 seeds: 402 nodes, 4,738 edges, 397 candidates, 9 calls ($0.0008). Cold 24.1 s; warm 0.50 s median, 0.53 s p90 (5 runs).
  - Cold time is almost all CPU embedding of 400–600 new abstracts; each work is encoded once per installation.
- Not verified: numerical parity of the ONNX embeddings with the paper's sentence-transformers vectors; recommendation quality inside the app.

# Demo data (2026-12-19)
`python manage.py seed_demo [--reset] [--no-pdfs]` creates demo@example.com / Demo-predefence-2026 with the thesis project (paper-2 title and abstract), 11 real papers (OpenAlex, CC0), tags, a collection, 2 notes, 4 arXiv PDFs, a review (included / maybe / excluded with reason, a "Signal" column) and an IEEE draft with citations. Checked here: all 4 PDFs parsed; paper-2 recommendations for the project: 1,033 nodes, 9,549 edges, 18 OpenAlex calls, 27 s cold, citation-recommendation papers on top. The off-topic AlphaFold seed was not flagged (p ≥ 0.5), so the demo does not claim it.
