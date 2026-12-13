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
