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
