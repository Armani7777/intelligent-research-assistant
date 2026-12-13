# Architecture

Modular monolith. One Django project (API + Celery workers share domain services), one Vue SPA, PostgreSQL as the only authoritative store, Redis as broker/cache only, private file storage behind an adapter (local disk now, S3-compatible later). No microservices, no Kubernetes.

## Stack and pinned versions (registry versions checked 2026-12-13)

| Layer | Package | Latest seen | Plan to pin | Licence | Note |
|---|---|---|---|---|---|
| Frontend | vue | 3.5.47 | ^3.5 | MIT | |
| | vite / @vitejs/plugin-vue | 8.4.2 / 6.1.1 | 8.x / 6.x | MIT | plugin peer supports vite 5–8 |
| | typescript | 7.0.2 (latest), 6.0.3 | **6.0.x** | Apache-2.0 | D-005 |
| | vue-tsc | 3.4.1 | 3.x | MIT | verify against TS 6 in Phase 1 |
| | pinia / vue-router / vue-i18n | 4.1.0 / 5.7.1 / 11.5.0 | current majors | MIT | |
| | tailwindcss | 4.3.5 | 4.x | MIT | CSS-first config, tokens as CSS variables |
| | shadcn-vue (+ reka-ui) | 2.9.0 / 2.12.0 | copy-in components | MIT | components vendored into repo |
| | lucide-vue-next | 1.0.0 | 1.x | ISC | |
| | @tiptap/core, @tiptap/vue-3 | 3.35.2 | 3.x, free extensions only | MIT | Phase 7 |
| | pdfjs-dist | 6.5.438 | 6.x | Apache-2.0 | Phase 5 |
| | cytoscape / echarts | 3.35.1 / 6.1.0 | V1 only | MIT / Apache-2.0 | Phase 8 |
| | @citation-js/core | 0.9.0 | optional preview | MIT | |
| | openapi-typescript | 7.13.0 | 7.x | MIT | typed client from OpenAPI |
| Tests | vitest / @playwright/test | 5.1.2 / 1.66.0 | | MIT / Apache-2.0 | Playwright uses system Chrome in the cloud container |
| Backend | Django | 6.1.4, LTS 5.2.20 | **5.2 LTS** | BSD-3 | D-004 |
| | djangorestframework | 3.18.3 | 3.18 | BSD-3 | supports Django 5.2–6.1 |
| | drf-spectacular | 0.30.0 | 0.30 | BSD-3 | OpenAPI 3 |
| | django-allauth | 65.23.1 | 65.x | MIT | headless auth flows |
| | psycopg | 3.3.10 | 3.3 | LGPL-3.0 | used as a library, unmodified: acceptable |
| | pgvector (py) | 0.5.1 | 0.5 | MIT | Phase 6 |
| | celery / redis-py | 5.7.0 / 8.2.0 | | BSD-3 / MIT | Phase 5 |
| | httpx | 0.29.0 | | BSD-3 | provider adapters |
| | pypdf | 7.3.1 | 7.x | BSD-3 | D-007 |
| | citeproc-py | 0.13.1 | | BSD-2 | D-008 |
| | bibtexparser / rispy | 2.1.0 / 0.10.0 | | MIT / MIT | Phase 4 |
| | pytest-django | 4.14.0 | | BSD | |
| Infra | PostgreSQL + pgvector | PG 16.15 available locally | PG 16 or 17 + pgvector | PostgreSQL | Compose image `pgvector/pgvector:pg17` (pull not verifiable here) |
| | Redis | local `redis-server` | 7.x | — | not authoritative |
| Rejected | PyMuPDF | 2.2 | — | AGPL / commercial | D-007 |
| | citeproc-js | 2.5.0 | — | CPAL / AGPL | D-008 |

Python 3.13 (container) is supported by all backend packages above (`requires_python` ≤ 3.11).

## Repository layout (created only when a phase needs it)

```
backend/
  config/                 settings (base/dev/test/prod), urls, celery
  apps/accounts/          users, workspaces                       (Phase 2)
  apps/projects/                                                  (Phase 2)
  apps/papers/            canonical metadata, identifiers, dedup  (Phase 3)
  apps/search/            provider adapters, SearchRun, FTS       (Phase 3)
  apps/library/           items, collections, tags, notes, I/O    (Phase 4)
  apps/annotations/       assets, chunks, highlights              (Phase 5)
  apps/algorithms/        registry, contracts, baselines          (Phase 6)
  apps/assistant/         conversations, evidence, LLM providers  (Phase 6)
  apps/documents/         editor docs, versions, citations        (Phase 7)
  apps/reviews/, apps/experiments/                                (V1, not created earlier)
frontend/src/{app,features,components,lib,locales}
docs/  infra/  tests/  fixtures/
```

## Module dependency graph

```mermaid
graph LR
  accounts --> projects
  accounts --> library
  papers --> search
  papers --> library
  projects --> library
  library --> annotations
  annotations --> assistant
  algorithms --> search
  algorithms --> assistant
  library --> documents
  annotations --> documents
  papers -.V1.-> reviews
  library -.V1.-> reviews
  algorithms -.V1.-> experiments
  subgraph providers [Provider adapters: no Django models]
    openalex; crossref; arxiv; llm
  end
  search --> providers
  assistant --> llm
```

Rules: domain services do not import serializers or views; provider adapters return DTOs and never touch ORM models; every query on private data is filtered by `workspace` in the service layer (not only in views); multi-entity writes use `transaction.atomic`.

## Algorithm extension layer (Phase 6)

Typed `Protocol`s and versioned frozen dataclasses: `RetrievalRequest`, `Candidate`, `RankingRequest`, `RankedPaper`, `RecommendationRequest`, `EvidenceRequest`, `EvidenceResult`. A registry maps `(capability, algorithm_id, version)` → implementation with a validated config schema. Default baseline chosen by settings, never by UI code. Every run logs version, model, corpus snapshot, params, latency, failures. Ties broken by `(score desc, paper_id asc)`. A toy alternative ranker plus a test proves the swap needs no UI/API change (FR-10). The thesis SCEF method can enter only in Phase 10 as one more registered implementation behind a feature flag.

## AI providers

`LLMProvider.generate()` / optional `stream()`; separate `EmbeddingProvider.embed()`. Provider `none` is the default, so every non-AI workflow works without keys. Before any private text leaves the machine: explicit per-workspace consent naming provider, scope and retention uncertainty. Token/cost caps, timeouts, redacted logs. Retrieved text is wrapped as untrusted data. Citation IDs in answers are validated against the allowed source set and locators; answers from abstracts only are labelled as such.

Local embeddings: the owner's research already used `bge-small-en-v1.5` (33M params) and SPECTER2 on CPU/T4; bge-small on CPU fits a 15 GB machine for a 10k corpus. Benchmark before choosing (Phase 6).

## Security baseline

Session + CSRF, secure cookies in prod, CSP, upload size/type checks with content sniffing, authorized file serving, SSRF guard on any URL fetch (allow-listed hosts, block private IPs and redirects to them), rate limits, no secrets in git/logs (`.env` git-ignored, `.env.example` committed), dependency scanning (`pip-audit`, `npm audit`) in CI.
