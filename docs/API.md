# API contract outline — `/api/v1/`

Exact request/response schemas are written (in OpenAPI via drf-spectacular) **before** each phase is implemented; this file fixes the conventions and the endpoint inventory. The frontend client is generated from the OpenAPI schema with `openapi-typescript`.

## Conventions

- **Auth:** Django session cookie + CSRF token (`X-CSRFToken`), same-origin SPA. `Secure`, `HttpOnly`, `SameSite=Lax` in production. No JWT in localStorage.
- **Authorization:** every private resource is resolved through `workspace = request.user.workspace`; a foreign id returns **404** (not 403) to avoid id probing.
- **IDs:** UUID strings.
- **Pagination:** cursor pagination `?cursor=&page_size=` (max 100) → `{results, next, previous}`. Provider search uses provider pages and returns `{results, page, total_estimate, partial, provider}`.
- **Errors:** `{ "error": { "code": "validation_error", "message": "...", "fields": {"title": ["..."]}, "request_id": "..." } }`. `request_id` also in the `X-Request-ID` header and logs.
- **Idempotency:** `Idempotency-Key` header on imports, job creation, save-to-library.
- **Concurrency:** documents carry `revision`; `PUT` with stale `revision` → `409 conflict` with the server copy.
- **Jobs:** `202 Accepted` + `Location: /api/v1/jobs/{id}`; polling first, SSE later.
- **Provider status** surfaced in responses: `provider`, `cached`, `budget_remaining_usd` (when known), `rate_limited`.

## Endpoint inventory by phase

| Phase | Method & path | Purpose |
|---|---|---|
| 2 | `GET /auth/csrf`, `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | Session auth |
| 2 | `GET/POST /projects`, `GET/PATCH /projects/{id}`, `POST /projects/{id}/archive`, `POST /projects/{id}/restore` | Projects (no hard delete from UI) |
| 2 | `GET /health/live`, `GET /health/ready` | Health checks |
| 3 | `GET /papers/search?q=&year_from=&year_to=&type=&oa=&source=&sort=&page=` | Provider or local search (`source=openalex|local`) |
| 3 | `GET /papers/{id}`, `GET /papers/{id}/references` | Canonical paper, provenance, OA links |
| 3 | `POST /imports/corpus` (JSONL/CSV) | Local corpus import job |
| 4 | `GET/POST /library/items`, `PATCH/DELETE /library/items/{id}`, `POST /library/items/bulk` | Save (idempotent on paper), status, bulk move/tag |
| 4 | `GET/POST /collections`, `PATCH/DELETE /collections/{id}`, `POST/DELETE /collections/{id}/items` | Membership ≠ deletion |
| 4 | `GET/POST /tags`, `GET/POST/PATCH/DELETE /notes` | |
| 4 | `POST /imports/preview`, `POST /imports/{id}/commit` | BibTeX/RIS/CSV with error + duplicate report |
| 4 | `POST /exports` (`format=bibtex|ris|csv`) | |
| 4 | `GET/POST/DELETE /projects/{id}/papers` | Project membership |
| 5 | `POST /assets/upload`, `GET /assets/{id}`, `GET /assets/{id}/file`, `GET /assets/{id}/status` | Private PDFs, authorized serving |
| 5 | `GET/POST/PATCH/DELETE /assets/{id}/annotations` | Highlights |
| 6 | `GET /recommendations?seed_ids=&project=&top_k=` | Records algorithm version + scope |
| 6 | `GET/POST /conversations`, `GET/POST /conversations/{id}/messages`, `POST /messages/{id}/cancel` | Grounded chat with explicit scope |
| 6 | `GET/PUT /settings/ai` | Provider status, consent, caps (no secret values returned) |
| 7 | `GET/POST /documents`, `GET/PUT /documents/{id}`, `GET/POST /documents/{id}/versions`, `GET/POST /documents/{id}/citations`, `GET /documents/{id}/bibliography?style=apa|ieee`, `POST /documents/{id}/export` | Editor |
| all | `GET /jobs/{id}`, `POST /jobs/{id}/retry` | Background work |
| V1 | `/graphs`, `/reviews`, `/experiments` | Deferred |

---

## Phase 2 exact schemas (written before implementation, 2026-12-13)

All bodies JSON. Timestamps ISO-8601 UTC. Machine-readable source of truth: `GET /api/v1/schema` (OpenAPI 3.1 via drf-spectacular).

### Auth (session + CSRF)

| Endpoint | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `GET /auth/csrf` | none | — | `204`, sets `csrftoken` cookie | — |
| `POST /auth/register` | none, CSRF | `{email, password, display_name?}` | `201 User`, session started | `400 validation_error` (email taken → field `email`; Django password validators → field `password`) |
| `POST /auth/login` | none, CSRF | `{email, password}` | `200 User` | `400 invalid_credentials` (same message for unknown email and wrong password); `429 throttled` after 10/min per IP |
| `POST /auth/logout` | session, CSRF | — | `204` | `403 not_authenticated` |
| `GET /auth/me` | session | — | `200 User` | `403 not_authenticated` |

`User = {id: uuid, email: string, display_name: string, workspace_id: uuid, date_joined: datetime}`

Registration creates the user and exactly one `Workspace(owner=user)` in one transaction.

### Projects

| Endpoint | Request | Success |
|---|---|---|
| `GET /projects?status=active|archived&cursor=` | — | `200 {results: Project[], next, previous}`; default `status=active`, ordered by `updated_at desc, id` |
| `POST /projects` | `{title (1–200), question? (≤2000), description? (≤10000)}` | `201 Project` |
| `GET /projects/{id}` | — | `200 Project` |
| `PATCH /projects/{id}` | any of `title, question, description` | `200 Project` |
| `POST /projects/{id}/archive` | — | `200 Project` (idempotent) |
| `POST /projects/{id}/restore` | — | `200 Project` (idempotent) |

`Project = {id, title, question, description, status: "active"|"archived", created_at, updated_at, archived_at|null}`. No DELETE endpoint in Phase 2 (no accidental deletion; hard delete arrives with account/data deletion).

### Authorization rules

1. Every `/projects*` endpoint requires a session; otherwise `403 not_authenticated`.
2. Querysets are always `Project.objects.filter(workspace=request.user.workspace)` in the service layer. An id from another workspace returns **404 not_found**, identical to a non-existent id.
3. Unsafe methods require a valid CSRF token (`X-CSRFToken` header matching the cookie).

### Error envelope

`{"error": {"code": str, "message": str, "fields": {field: [str]} | {}, "request_id": str}}`, `X-Request-ID` echoed (client-supplied if it matches `[A-Za-z0-9-]{8,64}`, else generated).

### Health

`GET /health/live` → `200 {"status":"ok"}` (process up). `GET /health/ready` → `200 {"status":"ok","database":"ok"}` or `503` with `"database":"error"`.

---

## Phase 3 exact schemas (written before implementation, 2026-12-13)

### `GET /api/v1/papers/search`

Query: `q` (1–300 chars, required), `source=openalex|local` (default `openalex`), `year_from`, `year_to` (int), `type` (OpenAlex work type, openalex only), `oa=true`, `sort=relevance|date|citations`, `page` (≥1, ≤ 400), `per_page` (10–50, default 25).

`200`:
```json
{ "results": [PaperSummary], "page": 1, "per_page": 25, "total": 54478,
  "source": "openalex", "algorithm": "openalex-relevance" | "postgres-fts-ts_rank-v1",
  "cached": false, "cost_usd": 0.001,
  "budget": {"provider": "openalex", "spent_today_usd": 0.004, "limit_usd": 0.10, "resets_at": "...Z", "keyed": false} | null,
  "search_run_id": "uuid" }
```
`PaperSummary = {id, title, authors: [str] (≤ 10), authors_total, year, publication_date|null, venue|null, type|null, doi|null, arxiv_id|null, is_oa|null, oa_url|null, cited_by_count|null, abstract|null (≤ 600 chars), sources: ["openalex"|"arxiv-corpus"], missing: [str]}`.

Errors: `400 validation_error`; `429 budget_exhausted` (our daily cap reached before calling the provider; nothing is spent); `503 provider_rate_limited` (provider 429 after bounded retries); `502 provider_unavailable` (timeout, network, 5xx, malformed response). Each search writes a private `SearchRun` (workspace, query, source, filters, algorithm, result count, cost, latency, status, error code).

Results from OpenAlex are upserted into the shared public metadata store so each result has a stable `id` for detail pages and (Phase 4) saving. Deduplication: exact identifier match only (OpenAlex id → DOI → arXiv id); conflicting identifiers are never merged automatically.

### `GET /api/v1/papers/{id}`

`200 PaperDetail = PaperSummary + {abstract (full), authors: [{name, position, orcid|null}], identifiers: [{scheme, value, url}], provenance: [{provider, external_id, retrieved_at, licence}], language|null, references: null (not available yet)}`. Unknown id → `404`. Requires a session (metadata is public, but the API is for signed-in users).

### Local corpus import (operator command, not an HTTP endpoint in Phase 3)

`python manage.py import_corpus PATH --name NAME [--format jsonl|csv]`. Accepts the owner's arXiv JSONL (`arxiv_id, title, abstract, authors[], categories[], primary_category, publication_date, updated_date, pdf_url, collected_at`) and the plan's CSV (`id, title, category, category_code, published_date, updated_date, authors, first_author, summary, summary_word_count`). Validates each row, reports created / merged / skipped-with-reason counts, is idempotent (re-import of the same file hash is a no-op), and records provenance `arxiv-corpus:NAME`, licence "arXiv metadata CC0 1.0". User-facing imports (BibTeX/RIS/CSV with preview) are Phase 4.
