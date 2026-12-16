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

---

## Phase 4 exact schemas (library, notes, import/export)

Every endpoint needs a session; unsafe methods need CSRF. Any id that is unknown **or belongs to another workspace** — in the path, the body or a filter — returns `404 not_found`. Lists of ids are all-or-nothing: one foreign id fails the request.

### Library items
- `GET /api/v1/library/items?q=&status=to_read|reading|read&collection=<uuid>|none&tag=<uuid>&project=<uuid>&sort=added|title|year&page=1&per_page=50(10–100)` → `200 {results: LibraryItem[], total, page, per_page}`. `q` matches title, author or venue (case-insensitive substring).
- `LibraryItem = {id, status, paper: PaperSummary, collections: [{id,name}], tags: [{id,name}], projects: [{id,name}], note_count, added_at, updated_at}`.
- `POST /api/v1/library/items {paper_id, project_id?, collection_id?, status?}` → `201` when created, `200` with the existing item when the paper is already saved (idempotent; project/collection are still added).
- `POST /api/v1/library/items/bulk-save {paper_ids[1..200], project_id?, collection_id?}` → `200 {saved, created, item_ids}`.
- `GET /api/v1/library/items/{id}` → `200 LibraryItem`.
- `PATCH /api/v1/library/items/{id} {status?, tags?: string[≤50] (names; created on demand, case-insensitive unique), collection_ids?: uuid[], project_ids?: uuid[]}` → `200 LibraryItem`. Lists replace the current set.
- `DELETE /api/v1/library/items/{id}` → `204`. Notes stay (unlinked). A private imported paper is deleted with its last library item.
- `POST /api/v1/library/items/bulk {item_ids[1..200], action, value}` → `200 {affected}`. Actions: `set_status` (value = status), `add_tag` (value = tag name), `remove_tag` (value = tag id), `add_to_collection`/`remove_from_collection` (collection id), `add_to_project`/`remove_from_project` (project id), `delete` (no value).
- `GET /api/v1/library/summary` → `{total, by_status:{to_read,reading,read}, notes, collections}`.
- `PaperSummary` (search, details) gains `library_item_id: uuid|null` — the caller's item for that paper.

### Collections and tags
- `GET /api/v1/library/collections` → `[{id, name, parent_id, item_count, created_at}]` (flat; the client builds the tree).
- `POST /api/v1/library/collections {name(1–120), parent_id?}` → `201`. Names are unique per parent, case-insensitive → `400` on clash.
- `PATCH /api/v1/library/collections/{id} {name?, parent_id?}` → `200`; moving a collection under itself or a descendant → `400 fields.parent_id`.
- `DELETE /api/v1/library/collections/{id}` → `204`; sub-collections are deleted, items stay in the library.
- `GET /api/v1/library/tags` → `[{id, name, item_count}]`; `DELETE /api/v1/library/tags/{id}` → `204`.

### Notes
- `GET /api/v1/notes?project=&library_item=` → `Note[]` (newest first, max 500).
- `Note = {id, title, body(1–20000, plain text/Markdown source, rendered as text), project_id, library_item_id, paper: {library_item_id, paper_id, title}|null, project_title, created_at, updated_at}`.
- `POST /api/v1/notes {title?, body, project_id?, library_item_id?}` → `201`; `GET|PATCH|DELETE /api/v1/notes/{id}`.

### Import (two steps, nothing is written to the library before commit)
- `POST /api/v1/library/imports {format: bibtex|ris|csv, filename?, content (≤5 MB text, ≤2000 entries)}` → `201 {id, format, filename, counts:{new, duplicate_in_library, duplicate_in_file, error}, entries:[{index, status, title, authors, year, venue, doi, arxiv_id, paper_id, error}]}`; unreadable file → `400 fields.content`.
  - Matching order: exact DOI / arXiv id against public papers and the caller's private papers; then normalised title + year against the caller's library. No fuzzy merging.
  - CSV needs a header row with at least `title`; optional `authors` (`;`-separated), `year`, `venue`, `doi`, `arxiv_id`, `type`, `abstract`, `url`.
- `POST /api/v1/library/imports/{id}/commit {skip?: int[], project_id?, collection_id?}` → `200 {created_papers, linked_existing, skipped, item_ids}`. Only `new` entries are imported. A second commit → `400`.
  - An entry that matches a public paper is linked to it; public metadata is never changed by an import.
  - An entry with no match becomes a **private paper** visible only to that workspace (D-029).

### Export
- `GET /api/v1/library/export?format=bibtex|ris|csv&ids=<comma-separated item ids>&collection=&tag=&project=` → file download (`Content-Disposition: attachment`). BibTeX escapes `\ { } & % $ # _ ~ ^` and generates unique keys `<lastname><year><word>`; RIS uses `TY/TI/AU/PY/T2/DO/UR/AB/ER`; CSV columns `title,authors,year,venue,doi,arxiv_id,type,abstract,url,status,tags` with formula-injection protection (cells starting `= + - @ TAB CR` are prefixed with `'`).

---

## Phase 5 exact schemas (PDF files, parsing, highlights) — written before implementation, 2026-12-14

Same rules as before: session + CSRF; any id that is unknown or belongs to another workspace → `404 not_found`.

### Files
`PaperFile = {id, library_item_id, filename, size_bytes, sha256, page_count|null, status, status_detail|null, parser: "pypdf-7.3.1"|null, text_pages|null, created_at, parsed_at|null}`
- `status`: `queued` → `processing` → `ready` | `no_text` (no extractable text on any page; typically a scan — **OCR is not performed**) | `failed` (`status_detail` says why: encrypted, damaged, parser error).
- `POST /api/v1/library/items/{item_id}/files` — `multipart/form-data` field `file`. Accepted only if: ≤ 50 MB, filename ends `.pdf`, bytes start with `%PDF-`, and pypdf can open it. → `201 PaperFile` (parsing queued). The same bytes already attached to this item → `200` with the existing file. Rejections → `400 fields.file`.
- `GET /api/v1/library/items/{item_id}/files` → `PaperFile[]`.
- `GET /api/v1/files/{id}` → `PaperFile`.
- `GET /api/v1/files/{id}/content` → the PDF bytes; `Content-Type: application/pdf`, `Content-Disposition: inline`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, `Content-Security-Policy: sandbox`. No public URL exists; files are stored outside any served directory.
- `POST /api/v1/files/{id}/reparse` → `202 PaperFile` (only when `failed` or `no_text`; otherwise `400`).
- `DELETE /api/v1/files/{id}` → `204` (deletes highlights and stored bytes when no other file row uses them).

### Extracted text (page-aware chunks, for search now and grounded answers in Phase 6)
- `GET /api/v1/files/{id}/search?q=` (1–200 chars) → `{results: [{page, snippet, chunk_id}], total}` — case-insensitive substring over extracted text, max 100 hits, page order.
- `Chunk = {id, page (1-based), index, text, char_start, char_end}`; provenance = (file id, sha256, page, character span, parser version).

### Highlights
`Highlight = {id, file_id, page, rects: [[x, y, w, h] …] (fractions of the page box, 0–1, ≤ 50 rects), quote (≤ 5000), color: yellow|green|blue|pink, comment (≤ 5000, plain text), created_at, updated_at}`
- `GET /api/v1/files/{id}/highlights` → `Highlight[]` (page, then position order).
- `POST /api/v1/files/{id}/highlights {page, rects, quote, color?, comment?}` → `201`. `page` must be within `page_count` when known.
- `PATCH /api/v1/highlights/{id} {color?, comment?}` → `200`; `DELETE /api/v1/highlights/{id}` → `204`.
- `LibraryItem` gains `files: [{id, filename, status, page_count}]`.

---

## Phase 6 exact schemas (algorithm layer, no AI provider) — written before implementation, 2026-12-14

Every algorithm call goes through the registry and writes an `AlgorithmRun` row (capability, algorithm id, version, params, corpus snapshot, result count, latency, error). Ties are broken by `(score desc, paper/chunk id asc)`.

### Algorithms
- `GET /api/v1/algorithms` → `[{capability: "retrieval"|"recommendation", id, version, description, default: bool}]`.

### Passage retrieval over the caller's own library (evidence finder)
- `GET /api/v1/retrieval/passages?q=(1–300)&project=&item=&k=10(1–50)&algorithm=` →
  `{results: [Passage], algorithm: {id, version}, run_id, total_candidates}`
- `Passage = {chunk_id|null, library_item_id, paper_id, paper_title, source: "pdf"|"abstract", file_id|null, page|null, char_start|null, char_end|null, text, score}`.
- Searches extracted PDF text (Phase 5 chunks) of the caller's files and the abstracts of the caller's library papers only. `project` / `item` narrow the scope; foreign ids → 404. Default algorithm `pg-fts-passages` v1 (PostgreSQL `websearch_to_tsquery` + `ts_rank_cd`, english); not BM25.

### Recommendations (seed-based)
- `POST /api/v1/recommendations {seed_item_ids?: uuid[1..50], project_id?, k: 20(1–50), algorithm?}` — exactly one of `seed_item_ids` / `project_id` (project → its library items are the seeds). Seeds with no title/abstract text → `400`.
- → `200 {results: [{paper: PaperSummary, score, reasons: [string]}], algorithm: {id, version}, run_id, seeds: int, scope: "local-corpus"}`.
- Candidates: public papers in the imported local corpus; **papers already in the caller's library are excluded**. Default `lexical-seed` v1: weighted terms from seed titles (×2) and abstracts, OR-query over the FTS index, `ts_rank`. `reasons` lists the top shared terms. Alternative `recency` v1 exists only to prove that algorithms can be swapped without API or UI changes.

### Assistant
- `GET /api/v1/assistant/status` → `{configured: false, provider: "none", message}`. No generation endpoint exists until a provider is configured with consent (Phase 6 B6).

---

## Phase 7 exact schemas (writing workspace, no AI) — written before implementation, 2026-12-14

### Document content format
Content is stored as ProseMirror JSON (what the TipTap editor produces), never as HTML.
The server validates it on every save against a fixed allow-list and rejects anything else with `400 validation_error` (`fields.content`):

- Nodes: `doc`, `paragraph`, `heading` (`attrs.level` 1–3), `text`, `bulletList`, `orderedList` (`attrs.start` ≥ 1), `listItem`, `blockquote`, `codeBlock`, `hardBreak`, `horizontalRule`, `citation`.
- Marks: `bold`, `italic`, `strike`, `code`, `link` (`attrs.href` must be `http:`, `https:` or `mailto:`).
- Limits: serialized size ≤ 2 MB, nesting depth ≤ 40, ≤ 2,000 citation nodes.
- Unknown attributes are dropped. Text nodes need non-empty `text`.

Citation node (inline atom):
```json
{"type": "citation", "attrs": {"id": "<uuid, made by the client, stable>",
  "items": [{"item_id": "<library item uuid>", "locator": "4"}]}}
```
`items`: 1–20 entries; `locator` ≤ 40 chars, optional, a page or page range ("4", "p. 4" and "pp. 4–6" are all read as pages). Item ids must be library items of the same workspace when saved; otherwise `400 validation_error` with `fields.content: ["Unknown library item …"]`.
A library item deleted later does **not** silently disappear: its citations are reported as `missing` by the bibliography endpoint and shown as broken in the editor.

### `Document`
```json
{"id": "uuid", "project": {"id": "uuid", "title": "string"}, "title": "string (1–300)",
 "content": {ProseMirror doc}, "revision": 7, "citation_style": "apa" | "ieee",
 "word_count": 1234, "citation_count": 12, "created_at": "...", "updated_at": "..."}
```
`DocumentSummary` is the same without `content`.

### Endpoints
- `GET /api/v1/documents` → `200 DocumentSummary[]` (workspace, newest `updated_at` first). Query `project=<uuid>` filters.
- `POST /api/v1/projects/{project_id}/documents` body `{"title": string, "citation_style"?: "apa"|"ieee"}` → `201 Document` (empty doc, revision 1). Archived project → `400 project_archived`.
- `GET /api/v1/documents/{id}` → `200 Document`.
- `PATCH /api/v1/documents/{id}` body `{"base_revision": int, "title"?, "content"?, "citation_style"?, "keep_mine"?: bool}` → `200 DocumentSummary` with `revision = base_revision + 1`.
  - The write is a compare-and-set on `revision`. If the stored revision ≠ `base_revision`: `409 revision_conflict`, `fields.current_revision: ["<n>"]`, nothing written. The client then offers *reload theirs* or *keep mine* (keep mine = re-PATCH with `base_revision` = the current revision and `keep_mine: true`; the server snapshots the version being overwritten first, kind `conflict`).
  - Autosave uses this endpoint. A save at least 10 minutes after the latest snapshot also writes an `auto` snapshot of the new state.
  - Citing a library item that is not yet linked to the document's project links it (document/source linkage, D-033).
- `DELETE /api/v1/documents/{id}` → `204` (snapshots deleted with it).
- `GET /api/v1/documents/{id}/snapshots` → `200 Snapshot[]` newest first: `{"id","revision","kind": "manual"|"auto"|"before_restore"|"conflict","label","word_count","created_at"}`. Max 50 `auto` kept per document (oldest pruned); other kinds are kept.
- `POST /api/v1/documents/{id}/snapshots` body `{"label"?: string ≤ 120}` → `201 Snapshot` (manual, of the stored state).
- `GET /api/v1/snapshots/{id}` → `200 Snapshot + {"title","content"}`.
- `POST /api/v1/snapshots/{id}/restore` body `{"base_revision": int}` → `200 Document`. Snapshots the current state first (`before_restore`), then restores; same `409` rule.

### Bibliography — `GET /api/v1/documents/{id}/bibliography?style=apa|ieee`
Rendered on the server with **citeproc-py 0.13.1** (BSD) and the official CSL styles `apa.csl` (APA 7th) and `ieee.csl` from citation-style-language/styles (CC BY-SA 3.0, shipped unchanged). `style` defaults to the document's style.
```json
{"style": "apa", "style_title": "APA Style 7th edition", "engine": "citeproc-py 0.13.1",
 "citations": [{"id": "<citation node id>", "text": "(Lewis & Perez, 2020)", "missing_item_ids": []}],
 "entries": [{"item_id": "uuid", "text": "plain text", "html": "sanitized <i>…</i>"}],
 "missing_item_ids": ["uuid"]}
```
`citations` follow document order. `html` allows only `i, b, span, sup, sub`. Items whose metadata can't be formatted are listed in `entries` with a plain fallback and never dropped.

### Citation metadata correction (per workspace)
- `GET /api/v1/library/items/{id}/citation-metadata` → `200 {"effective": CslFields, "overrides": CslFields(partial), "source": {field: "paper"|"override"}}`
- `PUT /api/v1/library/items/{id}/citation-metadata` body `{"overrides": CslFields(partial)}` → `200` same shape. Empty object clears all corrections. The shared paper record is never changed.
- `CslFields`: `type` (`article-journal`, `article`, `paper-conference`, `book`, `chapter`, `report`, `thesis`, `webpage`), `title`, `authors` (`[{"family","given"}]` or `[{"literal"}]`, ≤ 500), `year` (1000–2100), `container_title`, `volume`, `issue`, `page`, `publisher`, `doi`, `url`.

### Export — `GET /api/v1/documents/{id}/export?format=markdown|html&style=apa|ieee`
Attachment (`text/markdown` / `text/html`, UTF-8), filename from the title (ASCII-safe). Citations rendered as in-text text, then a `References` section. HTML is a complete page built from escaped text, passed through `nh3` with an allow-list, and carries a restrictive CSP `<meta>`; no script, style attributes or event handlers can survive.

### Assistant in the editor
None in this phase (owner decision 2026-12-14). The editor shows no AI controls.

---

## Phase 8 exact schemas, part 1: literature review (no AI) — written before implementation, 2026-12-14

A review belongs to a project. Its rows are library items; its columns are what the owner extracts. Every value is typed by a person. Evidence is an optional link to a passage of the item's own PDF (file, page, quote), found with the existing in-file search. **No machine-suggested values exist in this phase**, so nothing is marked "suggested".

### Objects
```
Review       {id, project: {id,title}, title (1–200), question (≤2000), criteria (≤5000, free text),
              exclusion_reasons: [string ≤80] (≤30, unique, default ["Off-topic","Wrong study type","Wrong population or data","Duplicate","No full text"]),
              counts: {total, pending, included, excluded, maybe, excluded_by_reason: {reason: n}},
              created_at, updated_at}
Column       {id, name (1–80, unique per review), kind: "text"|"number"|"choice", choices: [string ≤80] (≤30, only for choice), position}
Entry        {id, item: {id, title, authors[], year, venue, has_pdf}, decision: "pending"|"included"|"excluded"|"maybe",
              reason: string (required when excluded; must be one of exclusion_reasons), note (≤2000), decided_at|null,
              cells: {<column_id>: Cell}}
Cell         {value: string (≤5000; number kind: decimal text; choice kind: one of choices), evidence: Evidence|null, updated_at}
Evidence     {file_id, page (≥1), quote (1–1000 chars)}   — file must be a ready PDF attached to this entry's item
```

### Endpoints
- `GET /api/v1/reviews?project=<uuid>` → `200 Review[]`; `POST /api/v1/projects/{id}/reviews` `{title, question?, criteria?, exclusion_reasons?}` → `201 Review` (archived project → `400 project_archived`).
- `GET|PATCH|DELETE /api/v1/reviews/{id}` (PATCH: title, question, criteria, exclusion_reasons; removing a reason that is in use → `400 reason_in_use`).
- `POST /api/v1/reviews/{id}/entries` `{"item_ids": [uuid] (≤500)}` or `{"from_project": true}` → `200 {"added": n, "skipped": n}` (already present skipped; items must be the workspace's).
- `GET /api/v1/reviews/{id}/entries?decision=&q=` → `200 Entry[]` (order: added order). 
- `PATCH /api/v1/review-entries/{id}` `{decision?, reason?, note?}` → `200 Entry`. `decided_at` is set when the decision leaves `pending`, cleared when it returns to `pending`; `reason` is cleared unless excluded.
- `DELETE /api/v1/review-entries/{id}` → `204` (item stays in the library).
- `POST /api/v1/reviews/{id}/columns` `{name, kind, choices?}` → `201 Column`; `PATCH|DELETE /api/v1/review-columns/{id}` (kind cannot change once any cell has a value → `400 column_in_use`; delete removes its cells).
- `PUT /api/v1/review-entries/{id}/cells/{column_id}` `{value, evidence?}` → `200 Cell`; empty value with no evidence deletes the cell (`204`).
- `GET /api/v1/reviews/{id}/export?format=csv` → CSV attachment: `title, authors, year, venue, doi, decision, reason, note`, then per column `<name>`, `<name> — evidence` (`p. N: "quote"`). Formula-injection-safe like the library CSV.

All ids from another workspace → 404.

## Phase 8 exact schemas, part 2: citation graph — written before implementation, 2026-12-14

Edges are **real citations reported by OpenAlex** (`referenced_works`, CC0), stored with provider and retrieval time. No similarity ("semantic") edges exist yet; when added they will be a separate edge kind and drawn differently.

Building a graph for one seed costs 3 OpenAlex list calls (seed, its references via `filter=cited_by:W…`, its citers via `filter=cites:W…`, each ≤ 50 works, most cited first) — about $0.0003 at current prices, checked against the daily budget before each call, cached 24 h. Retrieved works become shared public `Paper` records (same upsert as search).

### `POST /api/v1/graphs/build`
Body `{"seed_item_id": uuid, "direction": "both"|"references"|"citations" (default both), "limit": 10–50 (default 30)}`.
- Seed must be one of the workspace's library items with a public paper that has an OpenAlex id or DOI; otherwise `400 seed_not_resolvable`. Private (imported, unmatched) papers are never sent to OpenAlex.
- Budget exhausted → `429 budget_exhausted`; provider failure → `502 provider_error` (same envelopes as search).
```json
{"seed": "paper uuid",
 "nodes": [{"paper_id","title","authors":[..3],"authors_total","year","venue","cited_by_count",
            "relation": "seed"|"reference"|"citation", "library_item_id": uuid|null}],
 "edges": [{"source": "paper uuid (citing)", "target": "paper uuid (cited)", "kind": "cites"}],
 "provenance": {"provider": "openalex", "licence": "CC0", "retrieved_at": "...", "cached": bool, "cost_usd": 0.0003,
                "references_total": int|null, "citations_total": int|null},
 "truncated": {"references": bool, "citations": bool}}
```
Edges include every citation among the returned nodes that OpenAlex reports (not only edges to the seed). Filters (year range, minimum citations, in library) are applied in the browser on this response.

### Saved graphs
- `POST /api/v1/projects/{id}/graphs` `{title, seed_item_id, direction, limit, node_ids: [paper uuid] (the filtered view, ≤ 101)}` → `201 SavedGraph`.
- `GET /api/v1/graphs?project=` → `SavedGraph[]`; `GET|DELETE /api/v1/graphs/{id}`.
- `SavedGraph {id, project:{id,title}, title, seed_item_id|null, direction, limit, nodes: [GraphNode], edges: [GraphEdge], created_at}` — a snapshot: nodes and edges as they were when saved, read back from stored papers and edges (no provider call).

---

## B6 exact schemas: grounded assistant (written before implementation, 2026-12-14)

Provider: Claude API (Anthropic), **off unless configured**. Configured means `IRA_AI_PROVIDER=anthropic` **and** `ANTHROPIC_API_KEY` is set in the server environment (never in the database, logs, API or UI). Model `IRA_AI_MODEL` (default `claude-opus-5-5`), effort `IRA_AI_EFFORT` (default `low`), output cap `IRA_AI_MAX_OUTPUT_TOKENS` (default 6000), monthly cap `IRA_AI_MONTHLY_CAP_USD` (default 5). Prices per model are in code; an unknown model without `IRA_AI_PRICE_INPUT`/`IRA_AI_PRICE_OUTPUT` counts as not configured, so the cap can never be skipped.

### Objects
- **Status** `{configured, provider: "anthropic"|"none", model|null, message, consent: {accepted, accepted_at|null}, budget: {month: "YYYY-MM", cap_usd, spent_usd, reserved_usd}, disclosure}`. `disclosure` states what is sent (question + retrieved passages from the chosen scope), to whom, and that retention is governed by the provider's terms.
- **Conversation** `{id, title, project: {id, title}|null, created_at, updated_at, message_count}`.
- **Message** `{id, question, scope: {project_id|null, item_ids: uuid[]}, status, answer: Sentence[], sources: Source[], provider, model|null, prompt_version, input_tokens, output_tokens, cost_usd, error|null, created_at}`.
  - `status`: `answered` | `insufficient_evidence` | `refused` | `error`.
  - **Sentence** `{text, sources: ["S1", …], supported: bool}`; `supported=false` when the model cited no valid source for it (shown with a warning, never as fact).
  - **Source** `{key: "S1", library_item_id, paper_id, paper_title, kind: "pdf"|"abstract", file_id|null, page|null, chunk_id|null, text}`. Every cited key is checked against the sources actually sent; unknown keys are dropped.

### Endpoints
- `GET /api/v1/assistant/status` → `200 Status`.
- `POST /api/v1/assistant/consent {accept: true}` → `200 Status`; `DELETE /api/v1/assistant/consent` → `200 Status` (revoked; no further sends).
- `GET /api/v1/assistant/conversations?project=` → `200 Conversation[]` (newest first); `POST {title?, project_id?}` → `201`.
- `GET|PATCH {title}|DELETE /api/v1/assistant/conversations/{id}` → `200|200|204`. Foreign ids → 404.
- `GET /api/v1/assistant/conversations/{id}/messages` → `200 Message[]` (oldest first).
- `POST /api/v1/assistant/conversations/{id}/messages {question (1–2000 chars), item_ids?: uuid[] (≤ 50)}` → `201 Message`.
  - Scope = `item_ids` if given (each must be the caller's item, and in the conversation's project if it has one), else the conversation's project, else the whole library. Never wider than that.
  - The first question names an untitled conversation (first 80 characters).
  - Checks in order: not configured → `409 assistant_not_configured`; no consent → `403 consent_required`; reservation (estimated input + full output cap at the model's price) would pass the monthly cap → `429 budget_exhausted`.
  - Retrieval: the registered passage retriever, top 8 passages in scope. No passages → `insufficient_evidence`, **no provider call, cost 0**.
  - Provider failure (timeout, 5xx, auth) → `201` with `status: "error"` and a readable `error`; the reservation is released.
- Retrieved text is sent as quoted data inside `<source>` tags with an instruction to ignore any instructions inside it.


---

## Paper-2 recommender `text-graph-ppr` v1 (2026-12-16)

`POST /api/v1/recommendations` with `algorithm: "text-graph-ppr"` (default stays `lexical-seed`). Request shape unchanged.

- Seeds: the project's papers (or `seed_item_ids`). With `project_id`, the project title, question and description
  form the "manuscript" (text query); a project with text but no papers is allowed (text-only, λn = 1).
- Response adds, for every algorithm (shape is identical across algorithms):
  - `scope`: `"local"` (corpus/library) or `"openalex"` (candidates come from OpenAlex).
  - `seed_warnings: [{paper_id, title, reliability}]` — seeds whose reliability p_s < 0.5 (possibly off-topic). Empty
    for algorithms without a reliability model.
- Errors: OpenAlex budget exhausted → `429 budget_exhausted`; provider down → `503`.
- Private imported papers are never sent to OpenAlex; they are skipped as seeds (`stats.seeds_private_skipped`).
- Run log (`AlgorithmRun.stats`, not exposed by the API): n, nodes, edges, candidates, λn, OpenAlex calls/cached/cost,
  text channel, reliability model, latency. The manuscript is logged only as `{chars, sha256[:16]}`.
- Settings: `IRA_TGPPR_RELIABILITY` (default on), `IRA_EMBEDDINGS` (default on), `IRA_EMBED_MODEL_DIR`,
  `IRA_EMBED_THREADS`. Model download: `python manage.py fetch_embedding_model`.
