# STATUS

| Field | Value |
|---|---|
| Current phase | **Phase 0 — Repository and feasibility audit: complete** |
| Gate | **STOP — awaiting owner approval** of this audit and the Phase 1 scope in ROADMAP.md |
| Last updated | 2026-12-13 |
| Application code | None written (by design: Phase 0 forbids implementation) |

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
| Docker | CLI 29.9 present, **no daemon** (Compose cannot run here) | Unknown |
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
| 2026-12-13 | Phase 0 | Audit + docs complete. **STOP for approval.** |
