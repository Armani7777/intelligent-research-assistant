# Decision log

Status: **Approved** = owner approved in the master plan; **Proposed** = Claude's default, awaiting owner; **Rejected** = considered and dropped.

| ID | Date | Decision | Status | Reason / evidence |
|---|---|---|---|---|
| D-001 | 2026-12-13 | Design direction: Minimal Academic + Modern Professional | Approved | Master plan §1 |
| D-002 | 2026-12-13 | English-first UI, i18n keys from day one, RU/KK later | Approved | Master plan §1 |
| D-003 | 2026-12-13 | Vue 3 + TS + Vite frontend, Django + DRF backend, modular monolith | Proposed (plan default) | Fits owner's prior repos (Vue/TS frontends, Python backends). All MIT/BSD/Apache. |
| D-004 | 2026-12-13 | **Django 5.2 LTS** instead of 6.1 | Proposed | drf-spectacular 0.30 classifiers stop at Django 6.0; 5.2 LTS supported to 2028-04. |
| D-005 | 2026-12-13 | **Pin TypeScript 6.0.x**, not 7.0 | Proposed | TS 7 (native) is npm `latest`; vue-tsc compatibility unverified. Re-check at Phase 1. |
| D-006 | 2026-12-13 | PostgreSQL 16+ with pgvector; PostgreSQL FTS as first lexical baseline (labelled "PostgreSQL FTS", never "BM25") | Proposed (plan default) | Container has PG 16.15; pgvector Python 0.5.1 (MIT). |
| D-007 | 2026-12-13 | PDF text extraction with **pypdf** (BSD); **PyMuPDF rejected** | Proposed | PyMuPDF is AGPL/commercial dual licence. |
| D-008 | 2026-12-13 | Citation formatting with **citeproc-py** (BSD) server-side; **citeproc-js rejected**; CSL styles shipped with CC BY-SA attribution | Proposed | citeproc-js is CPAL/AGPL. Alternative: citation-js (MIT) in the browser for previews. |
| D-009 | 2026-12-13 | Editor: TipTap 3 core + free extensions only (MIT) | Proposed | No paid "Pro" extensions. |
| D-010 | 2026-12-13 | Auth: Django session + CSRF (django-allauth for registration flows), no JWT in localStorage | Approved | Master plan §4 |
| D-011 | 2026-12-13 | OpenAlex primary provider; Crossref enrichment; arXiv adapter; Semantic Scholar deferred to V1 behind key | Proposed | Verified limits/licences in COMPETITORS.md; S2 licence restricts display and returned nothing unauthenticated. |
| D-012 | 2026-12-13 | Local corpus importer accepts arXiv **JSONL** (owner's real data) and the CSV schema named in the plan | Proposed | Owner's corpora in `arxiv-similar-paper-retrieval/data/*.jsonl`; the CSV in the plan was not found. |
| D-013 | 2026-12-13 | No Docker daemon in the cloud dev container: develop/test natively with PG + Redis here; Compose verified on owner machine at Phase 2 gate | Proposed | Environment audit. |
| D-014 | 2026-12-13 | Default spend $0; no paid provider required for any non-AI workflow | Approved | Master plan §1 |
| D-015 | 2026-12-13 | Research (thesis/) and product data strictly separated; research algorithm enters only in Phase 10 through the registry, behind a feature flag | Approved | Master plan §0, §4 |
| D-016 | 2026-12-13 | Code repository: new private GitHub repo `intelligent-research-assistant` | **Open — owner to decide** | Plan forbids pushing without permission. Until then: local git + copy in project files. |
| D-017 | 2026-12-13 | UI primitives from **reka-ui** (the library shadcn-vue builds on) with our own small shadcn-style components in `src/components/ui`; shadcn-vue CLI not run | Proposed | Same result (vendored, MIT), no dependency on the shadcn registry host; fewer generated files to review. |
| D-018 | 2026-12-13 | Sidebar becomes a drawer below **1024 px** (spec said ≤768) | Proposed | At 768 px a 248 px sidebar left too little width for Discover/Library (see Phase 1 screenshots). |
| D-019 | 2026-12-13 | TypeScript 6.0.3 + vue-tsc 3.4.1 verified working together | Approved by test | `vue-tsc -b` passes in Phase 1. TS 7 still not used. |
| D-016 | 2026-12-13 | Code repository: private `Armani7777/intelligent-research-assistant` | **Approved** (owner, decision card) | Phase 0 on `main`; Phase 1 on branch `phase-1-prototype`. |
| D-020 | 2026-12-13 | Phase 2 auth uses Django's own auth + session via small DRF views, not django-allauth | Proposed | Fewer moving parts for email+password; allauth (MIT) can be added when password reset / email verification are needed. |
| D-021 | 2026-12-13 | Dev proxy keeps the browser `Host` (`changeOrigin: false`) so Django's CSRF Origin check passes without trusting extra origins | Approved by test | Default Vite shorthand rewrote Host and every POST failed CSRF (caught by e2e). |
| D-022 | 2026-12-13 | `openapi-typescript` installed with an npm override to accept TypeScript 6 (its peer range says ^5) | Proposed | Generator works with TS 6 (verified); revisit when upstream widens the range. |
| D-023 | 2026-12-13 | No project DELETE endpoint; archive/restore only | Approved (plan: no accidental deletion) | Hard deletion arrives with account/data deletion (privacy requirement). |
| D-024 | 2026-12-13 | Passwords: min 10 chars + Django common/numeric/similarity validators; login throttled 10/min per client | Proposed | NFR security baseline. |
| D-025 | 2026-12-13 | Authors stored per paper (`Authorship.name` + optional OpenAlex/ORCID ids); a shared `Author` entity is deferred | Proposed | Name disambiguation is out of MVP scope; keeps imports exact. ERD's Author table deferred. |
| D-026 | 2026-12-13 | Local corpus import is an operator command (`import_corpus`), not an HTTP endpoint, in Phase 3 | Proposed | User-facing imports with preview are BibTeX/RIS/CSV in Phase 4. |
| D-027 | 2026-12-13 | OpenAlex works without a key at $0.10/day; budget meter enforces the cap before each call; 24 h response cache | Approved by test | Live smoke test passed keyless (cost $0.001/search, meter matched). A free key raises the cap to $1/day. |
| D-028 | 2026-12-13 | arXiv corpus papers get both `arxiv` and DataCite `doi` (10.48550/arxiv.ID) identifiers, so OpenAlex results merge into them by exact id | Approved by test | Contract test: OpenAlex record merges into the imported corpus paper; conflicting ids stay with their paper. |

## D-029 — Imported references that match no public paper stay private (2026-12-13)
**Context:** BibTeX/RIS/CSV imports contain user-written metadata. Papers are shared public records; writing user text into them would leak one user's library into another user's search results and could corrupt canonical metadata.
**Decision:** An entry whose DOI/arXiv id matches a known public paper links to it and never edits it. Any other entry becomes a `Paper` with `owner_workspace` set: visible only to that workspace, excluded from shared search, its identifiers kept in `private_identifiers` (not in the global identifier table, so a later provider record can never attach to it). It is deleted with its last library item.
**Not done yet:** resolving unmatched DOIs through OpenAlex at import time (singleton lookups are free) — a later improvement, so imported entries can become public canonical papers.

## D-030 — Exports are written by our own code; bibtexparser 2.1 and rispy 0.10 only parse (2026-12-13)
Both MIT. Writing BibTeX/RIS ourselves keeps escaping and key generation under test (round-trip tests), and avoids rispy's default numbered output. `URL_FORMAT_OVERRIDE` is disabled in DRF because `format` is a real export parameter.

## D-031 — PDF storage, parsing and scans (2026-12-14)
- Files live under `IRA_PRIVATE_MEDIA_ROOT` (default `backend/var/files`, git-ignored), content-addressed per workspace (`<workspace>/<sha[:2]>/<sha>.pdf`). No served URL exists; bytes are only streamed by an authorised view with `Cache-Control: private, no-store` and `Content-Security-Policy: sandbox`. The adapter has `save/open/delete`, so an S3-compatible backend can replace it.
- Validation before storing: ≤ 50 MB, `.pdf` name, `%PDF-` header, pypdf can open it (password-protected → rejected with a clear message). `cryptography` is added so pypdf can open AES-"encrypted" PDFs that have an empty user password.
- Parsing runs in Celery (Redis broker only) after the DB commit, retried 3× on database/IO errors; a parser crash marks the file `failed` with the reason and a manual "retry" endpoint. A PDF whose pages have no extractable text is `no_text` with the message that OCR is not available — **no OCR is attempted or implied**.
- Page-aware chunks of ~1,200 characters cut at paragraph/sentence/word boundaries; each chunk keeps (page, char_start, char_end) and the parser version, the provenance Phase 6 needs for grounded answers.
- Test PDFs are synthetic, generated by `backend/tests/fixtures/pdfs/make_pdfs.py` (reportlab, dev-only). No third-party PDFs are committed.

## D-032 — Phase 6 without an AI provider; embeddings deferred (2026-12-14)
Owner chose "Phase 6 without AI for now". Built: algorithm registry + run log, lexical passage retrieval over the owner's PDFs/abstracts with provenance, seed-based lexical recommendations, and an honest "not configured" assistant status. Local embeddings + pgvector are **deferred**: the local PostgreSQL has no `vector` extension and a CPU embedding model (bge-small) needs torch (~1 GB+) and a benchmark on the owner's machine (B3). The registry makes adding `embedding-seed` later a new registered implementation, not an API change. Retrieval quality is **not measured** yet (no labelled set); nothing in the UI claims a quality score.

## D-033 — Citing a library item links it to the document's project (2026-12-14)
Document/source linkage is implicit: when a saved document cites an item that is not yet in the document's project, the item is added to that project. Removing the citation does not unlink it (the user may still need the source). Reversible from the project's Sources tab.

## D-034 — Citations: citeproc-py + official CSL styles, rendered on the server (2026-12-14)
citeproc-js is CPAL/AGPL and was rejected (D-008). citeproc-py 0.13.1 (BSD-2-Clause-Views) renders the unmodified `apa.csl` and `ieee.csl` from citation-style-language/styles (CC BY-SA 3.0, attribution in `apps/documents/csl/README.md`). The editor stores only item ids and locators; the visible labels and the reference list always come from one server endpoint, so export and screen cannot disagree. Bibliography HTML is limited by `nh3` to `i, b, span, sup, sub`. Document content is ProseMirror JSON validated against an allow-list (TipTap 3.35.2, MIT), never stored HTML.

## D-035 — The GitHub repository is public (observed 2026-12-14)
D-016 recorded a private repository. On 2026-12-14 the GitHub API reports `visibility: public` (the owner created it). Nothing secret is committed (`.env` is git-ignored; checked), but code and planning docs are readable by anyone. Owner to confirm whether that is intended.

## D-036 — Citation map edges come only from OpenAlex reference lists (2026-12-14)
A map is built from three OpenAlex list calls around one seed: the seed lookup (DOI first, then OpenAlex id), `cited_by:W` (what the seed cites) and `cites:W` (who cites it), each capped at 10–50 most-cited works. Edges are stored only when OpenAlex reports them (`referenced_works`), with provider and retrieval time; no similarity or inferred edges are drawn. Imported private records are never sent to OpenAlex. The seed node is always the paper the user picked, even if the provider's id is already attached to another local record (dedupe conflict). Saved maps are a snapshot of paper ids; reopening one makes no provider call. In e2e/CI a local fake serves a real recorded OpenAlex response for one paper (DPR, CC0) and returns "unknown" for every other paper; it never rewrites records.

## D-037 — Review extraction is manual; screening reasons are required (2026-12-14)
The review matrix has no automatic extraction (that needs the AI provider, B6). Users fill typed cells (text, number, choice) and can attach evidence: a quote and page from the paper's own parsed PDF, found with the Phase 6 passage search. Excluding a paper requires a reason from the review's list, so the screening record can be reported (PRISMA-style counts). CSV export is formula-injection-safe, like the library CSV.

## D-038 — Specific error codes keep their message and fields (2026-12-14)
Found in Phase 8: errors raised with a specific code (e.g. `seed_not_resolvable`, `column_in_use`, `project_archived`) reached the client with an empty `message` and no `fields`, because the handler only read `non_field_errors`. The handler now takes the message from the field that raised it and keeps `fields`. Generic `validation_error` is unchanged. Covered by a regression test.

## D-039 — AI provider: Claude API, off until the owner adds a key (2026-12-14)
Owner: AI is needed for one month now and again before the thesis defence (summer), only for demonstrations; pay only then. Decision: the Claude API (Anthropic, pay-as-you-go prepaid credit, no subscription) behind a `GroundedAnswerProvider` interface; SDK `anthropic` 2.20.0 (Apache-2.0). Off unless `IRA_AI_PROVIDER=anthropic` and `ANTHROPIC_API_KEY` are in the server `.env`. Default model `claude-opus-5-5`, effort `low`, output cap 6,000 tokens, monthly cap **$5** for the whole installation, enforced before each call by reserving the worst case under a database lock. Per-question cost, tokens, model, prompt version and request id are stored; question and passage text are never logged. Structured output (JSON schema) gives sentences with source ids; ids are checked against the passages actually sent. Server-side refusal fallbacks (`fallbacks: "default"`) are on for models that support them. Explicit per-workspace consent, revocable, with a disclosure of what is sent and that retention follows Anthropic's terms. Prices are a table in code (Anthropic first-party rates, 2026-11); an unknown model without explicit prices counts as not configured so the cap can't be skipped. **Live integration unverified until the owner adds a key**; all tests use a fake provider.

## D-040 — Assistant retrieval matches any content word (2026-12-14)
The Phase 6 passage search requires every word (websearch AND). A natural question ("How does X affect Y?") then often finds nothing. The assistant turns the question into "word1 or word2 …" (content words of 3+ letters, max 30) and lets ts_rank_cd order passages; the evidence finder keeps AND semantics. PDF chunk and abstract ranks are not strictly comparable; up to 8 passages from both are sent and each is labelled pdf or abstract.

## D-041 — Paper-2 model connected as `text-graph-ppr` v1, exactly as in the paper (2026-12-16)
Owner chose "exactly as in the paper". Spec: `thesis/paper2/INTEGRATION_SPEC.md`; reference code: `thesis/scripts/v2/scef2lib.py`, `thesis/stage9/run_rel.py`, coefficients `thesis/stage9/lr.json` (read only, nothing in the research repo changed).
- **Same as the paper:** text channel T = mean of RRF(BM25) and RRF(bge-small-en-v1.5 cosine) over all candidates (depth 1000, k = 60, ties by index, seeds and library excluded before ranking); PPR α = 0.15, 20 iterations, undirected degree-normalized graph, dangling mass to the restart; restart λn·uniform(top-10 T) + (1−λn)·Σ w_s e_s / Σ w_s with λn = 3/(n+3); score = T + 1.7764·RRF(PPR over reachable candidates); seed weights w_s = p_s from the stage-9 logistic model lr-all (f_text, f_loo, f_ss, log n; γ = 1, the paper's "Ours"), used when n ≥ 3 (the model was fitted on n = 3, 5, 10, 20).
- **Different from the experiment, by necessity:** (1) candidate pool and graph are the OpenAlex neighbourhood of the seeds (references + up to 100 most-cited citing works per seed + 100 text-search hits for the project text), not the MasterSet pool; (2) BM25 is an own Lucene-variant implementation (k1 1.5, b 0.75, English stopwords), not `bm25s`; (3) embeddings run through the official ONNX export of the same model revision (`5c38ec7`) with ONNX Runtime, CLS pooling + L2 norm as in the repo's sentence-transformers config. Numerical parity with the sentence-transformers run is **not measured** (torch is not installable here; no recorded vectors were kept). (4) The query is "project title [SEP] question + description".
- Reliability coefficients were fitted on MasterSet; on OpenAlex graphs they are a heuristic. Seeds with p_s < 0.5 are shown to the user as "possibly off-topic", not removed.
- Fallbacks are explicit, never silent: no model files → BM25-only text channel and lr-loo reliability, recorded in the run log as such. The UI badge "Paper 2 model connected" shows the method is registered; the run log shows which text channel actually ran.
- Embedding vectors of public paper texts are cached in the database (`EmbeddingCache`, keyed by SHA-256 of revision + text). Project text is encoded per request and never stored. The 133 MB model is not in git: `manage.py fetch_embedding_model` (pinned revision, SHA-256 checked); the Docker image fetches it at build.
- Retrieval quality inside the app is not measured (no labelled set); the paper's numbers come from the research pipeline.
