# Intelligent Research Assistant — Development Master Plan

Version 0.1 | 2026-12-13 | Product and engineering specification for Claude Code

## 0. Execution contract

You are the implementation agent. The owner approves product decisions; ChatGPT assists with planning and review. Research into scientific novelty runs independently. Do not assume any candidate algorithm is validated. Do not modify the separate research repository or its datasets without permission.

Start with Phase 0 only. Inspect the repository, existing branches, dependencies, environment, and research interfaces if supplied. Preserve existing work. Produce a gap report and phase plan, then stop for approval. After approval implement one phase at a time, run checks, show screenshots for UI phases, and stop at each gate. Never claim tests passed unless actually run. Do not buy services, deploy publicly, expose secrets, or perform destructive migrations without explicit approval. Use English for code, UI, and technical documentation. Keep a decision log, status file, and small reviewable commits; do not push without permission.

## 1. Product vision and scope

Build a desktop-first research workspace for master's students, doctoral students and researchers. Support the lifecycle: research question → discovery → library → reading → synthesis → writing → experiments. Product integration is not itself scientific novelty. The owner is the initial pilot user. Individual private workspaces first; collaboration and billing later.

Approved: Minimal Academic + Modern Professional design; English-first UI with future Russian/Kazakh localization. Proposed defaults: Vue/Django modular monolith, local Docker Compose, low-cost data providers, optional AI credentials, no paid dependency required for core library/search. Revisit only with documented evidence.

### Competitor capability backlog

| Reference | Adopt | Release |
|---|---|---|
| Elicit | research-question search, screening, extraction matrix, evidence-linked synthesis | MVP search; V1 review |
| SciSpace | PDF reading, source chat, explanation | MVP |
| Jenni AI | rich editor, outline, citations, bibliography, source-aware suggestions, editing, review, Word/LaTeX export | MVP basic editor; V1 AI writing/export; V2 review |
| Zotero | collections, tags, notes, metadata corrections, BibTeX/RIS, deduplication | MVP |
| ResearchRabbit / Litmaps / Connected Papers | citation and similarity networks, seed recommendations, monitoring | V1 |
| Consensus / Scite | evidence synthesis, citation context, supporting/contrasting claims | V2, subject to evidence availability |
| NotebookLM | explicit source selection, grounded conversations | MVP |
| Rayyan | screening decisions, exclusion reasons, audit trail | V1 |
| Scholarcy | structured summaries | V1 |
| Paperpal / Overleaf | editing, equations, publication export | V1/V2 |
| Semantic Scholar / OpenAlex | scholarly metadata, discovery, graph | MVP/V1 |

References: https://docs.jenni.ai/docs/ ; https://help.jenni.ai/docs/research/library/ ; https://docs.jenni.ai/docs/ai-tools/ai-autocomplete/ ; https://libguides.ucmerced.edu/artificial-intelligence/ai-tools/for-research ; https://help.openalex.org/api/ ; https://help.openalex.org/access/pricing/ . This is a specialization map, not a verified feature-by-feature audit of paid plans. During Phase 0 verify current official documentation, API terms, quotas, license obligations and costs. Do not scrape proprietary services or clone branding.

## 2. Release boundaries

MVP-A: account, project, real metadata discovery, library, collections, tags, paper detail, BibTeX/RIS, basic notes. MVP-B: PDF upload/reader, highlights, grounded chat, basic recommendations, basic document editor with real citations and bibliography. V1: graph, review matrix, screening, extraction, writing autocomplete and editing, DOCX/LaTeX export, analytics, planner, monitoring, experiment registry. V2: evidence/contradiction analysis, research-gap hypotheses, advanced writing review, collaboration, advanced experiments and validated custom algorithms. Graph and full review are deliberately deferred from earlier broad MVP proposal to keep delivery achievable. Owner may reprioritize. No fake AI, fake citations or mock-only features counted as complete.

## 3. UX and information architecture

Routes: /login, /register, /app/overview, /app/projects, /app/projects/:id, /app/discover, /app/papers/:id, /app/library, /app/read/:assetId, /app/assistant, /app/explore, /app/reviews/:id, /app/documents/:id, /app/notes, /app/analytics, /app/lab, /app/settings. Project context selector; global library vs project membership explicit. Future routes hidden until functional. Preserve filters and scroll on back navigation. Deep links work after reload. Keyboard navigation, visible focus, accessible labels, reduced motion, responsive panels.

### Design tokens

Inter UI, Source Serif 4 optional editor. Lucide icons. Light: canvas #F8F9FC, surface #FFFFFF, border #E4E7EC, primary #4F63D2, text #182230. Dark: canvas #101319, surface #171B23, border #2B3240, primary #8998F5, text #F0F2F5. Validate contrast, add semantic muted/error/success/focus tokens. 4px spacing grid; radii 6/8/12px; sidebar 240–256px collapsed ~64px; header 56–64px; restrained motion 120–200ms. Light/dark/system. No excessive gradients, giant cards, decorative charts, or copied logos. Use i18n keys, locale-aware dates/numbers, flexible widths. Test 1440, 1280, 1024, 768 and 390px widths; mobile reading/basic operations usable, dense desktop tables scroll or adapt.

### Screen specifications

- Overview: global query, continue projects/documents, recent papers, actionable reading queue. Real counts only. Empty onboarding with create project/import/search actions.
- Projects: list and detail; title, question, description, status; tabs Overview, Sources, Notes, Documents, Reviews when available. Archive confirmation; no accidental global deletion.
- Discover: query, filters year/type/OA/source, sort relevance/date/citations, list/table toggle, selection, preview drawer, bulk save. Distinguish provider search from local corpus. Show provider, coverage, missing metadata, partial results, retry and quota state. URL-backed filters. Search loading skeleton, no-result guidance.
- Paper details: title, authors, abstract, year, venue, DOI, provenance, OA links, references when available, save/cite/read actions. Unknown values explicitly unknown.
- Library: collection tree, list/table, tags, reading status, metadata panel, bulk move/export, import preview, duplicate resolution. Removing collection membership differs from deleting library entry.
- Reader: PDF center, outline/thumbnails left, notes/chat right, resizable panels; zoom, page navigation, search, selection highlights, page-linked annotations; processing state separate from file availability. Unsupported scans explicit.
- Assistant: select project/papers, show scope, conversation history, streaming/cancel if provider supports, evidence chips open exact page or abstract, no evidence response, retry and cost limits. No silent scope expansion.
- Documents: outline left, editor center, sources/AI right; headings, lists, tables, links, undo/redo, autosave indicator, citation insertion by source ID, generated bibliography, version snapshots, conflict warning. AI suggestions never overwrite without acceptance. V1 inline completion with accept/reject, section prompts, rewrite preview, export.
- Explore (V1): seed selector, citation vs similarity edge legend, graph controls, node details, list alternative, bounded graph size, missing data notice.
- Reviews (V1): editable extraction columns, screening status/reasons, source snippets, manual correction, export CSV, distinguish machine suggestion from verified field.
- Analytics (V1): corpus scope and date filters, publication trends, topics and missingness, accessible data tables, no fabricated counts.
- Lab (V1): registry, dataset snapshot, algorithm/version/config, run status, metrics, comparison, artifact export. Separate experimental mode from default production ranking.
- Settings: profile, appearance, provider configuration status, privacy, data export/delete, no secret values in UI.

## 4. Architecture

Recommended stack: Vue 3 + TypeScript + Vite + Pinia + Vue Router + vue-i18n + Tailwind + shadcn-vue; Django + DRF + PostgreSQL + pgvector; Redis/Celery for background processing; PDF.js viewer; PDF parser selected after license review (PyMuPDF AGPL/commercial implications; consider pypdf); TipTap core or equivalent open-source editor after extension license check; Cytoscape.js and ECharts for V1. pytest, Vitest, Playwright, OpenAPI. Pin compatible versions and lock dependencies. Avoid microservices, Kubernetes, paid editor extensions and unnecessary infrastructure initially.

Suggested layout: backend/apps/{accounts,projects,papers,library,search,documents,annotations,assistant,algorithms,reviews,experiments}; frontend/src/{app,features,components,lib,locales}; docs/; infra/; tests/; fixtures/. Do not create empty apps for deferred features unless a concrete dependency requires them. Domain services independent of HTTP serializers. Provider adapters independent of domain models. API and workers share services. Private file storage adapter (local development; S3-compatible later). Redis not authoritative storage. Use database transactions for multi-entity changes.

### Data model (logical, refine in ERD before migrations)

User; Workspace(owner); Project(workspace,title,question,status); Paper(canonical metadata); PaperIdentifier(scheme,value unique); Author; Authorship(order); PaperSourceRecord(provider,external_id,raw/provenance,retrieved_at); CitationEdge(from,to,provider); LibraryItem(workspace,paper,status,unique pair); ProjectPaper(project,library_item); Collection(workspace,parent); CollectionItem; Tag; LibraryTag; FileAsset(workspace,checksum,storage_key,license,processing_status); PaperAttachment(library_item,asset); DocumentChunk(asset,page,offset,text,embedding_model_version); Annotation(asset,workspace,page,normalized geometry,quote); Note(workspace,project optional,source reference optional); Conversation(workspace,project,scope); Message; EvidenceLink(message,chunk or metadata reference); Document(workspace,project,editor_json,revision); DocumentVersion; DocumentCitation(document,stable citation id,library_item,locator); SearchRun(query,scope,provider,algorithm version); Job(status,attempts,error); AlgorithmVersion; DatasetSnapshot; ExperimentRun; MetricResult. Use UUIDs for public IDs; timestamps; constraints/indexes; workspace authorization on all private joins. Public metadata may be shared; private files/chunks/notes never shared across users. DOI normalized; dedup exact identifiers first, fuzzy matches require review. Never merge preprint and published versions silently.

### API contract

Version /api/v1/. Auth session + CSRF for same-origin browser, secure cookies in production; no JWT in localStorage. Endpoints for auth/me, projects, papers/search, papers/:id, library/items, collections, tags, imports, exports, assets/upload, assets/:id/status, annotations, notes, conversations/messages, documents/versions/citations, recommendations, jobs. V1 reviews/graphs/experiments. Pagination, typed filters, consistent error envelope (code/message/field errors/request_id), idempotency for imports/jobs, optimistic concurrency for document saves. Generate typed frontend client from OpenAPI. SSE or polling for jobs; streaming assistant optional with cancellation. Document exact schemas and authorization before implementing each phase.

### Algorithm extension contracts

Define typed Python protocols and versioned DTOs, not hardcoded algorithm names in UI. RetrievalRequest(query, filters, scope, top_k, corpus_snapshot); Candidate(paper_id, source, raw_score, provenance); RankingRequest(query, candidates, context, config); RankedPaper(paper_id, score, rank, optional explanation); RecommendationRequest(seed_ids, question, scope, exclusions, top_k); EvidenceRequest(claim, allowed_sources); EvidenceResult(source locator, label, uncertainty). Registry maps capability + algorithm id + version to implementation; validate config; default baseline selectable by configuration. Record version, model, dataset, parameters, latency and failure. Stable deterministic tie-break. Separate candidate generation from reranking. Missing scores handled explicitly. No claim of calibrated confidence without calibration. Add a toy alternative algorithm integration test demonstrating replacement without changing UI/API. Later support external worker adapter if necessary. Keep research datasets and production data isolated.

### Data sources and AI

OpenAlex initial external metadata provider; Crossref DOI enrichment and arXiv adapter after terms review. Local corpus import supports existing arXiv CSV fields (id,title,category,category_code,published_date,updated_date,authors,first_author,summary,summary_word_count) if provided; do not assume files exist. Validate schema, deduplicate, record source and date. Use PostgreSQL FTS as initial lexical baseline (do not label it BM25); local embeddings/pgvector after benchmark; actual BM25 optional separate baseline. Remote provider relevance distinct from local ranking. OpenAlex has budget-based access; official pricing currently describes $1/day free keyed usage, verify before implementation. Cache permitted metadata, enforce quotas, timeouts, backoff, bounded concurrency. No unrestricted bulk ingestion. Full text only from authorized OA locations or user uploads; metadata license does not grant PDF rights. No paywall bypass. Record provenance/license.

LLMProvider interface: generate, stream optional, embed separate interface; configurable local/remote provider, no key required for non-AI workflows. Explicit consent before sending private source text externally; disclose provider, scope and retention uncertainty. Budget/token caps, timeouts, redacted logs. Treat retrieved text as untrusted data, never instructions. Validate citation IDs against allowed sources and locators; show insufficient evidence; distinguish abstract-only answers. Store model/prompt version and provenance. No automatic scientific truth claims.

## 5. Functional acceptance criteria

FR-01 account isolation: two users cannot access each other's projects, files, notes, chat, documents or jobs by guessed IDs. FR-02 project CRUD/archive with persisted state. FR-03 real search returns normalized metadata, filters and pagination; provider failure visible. FR-04 save paper idempotently; collection membership and tags persist. FR-05 import valid BibTeX/RIS/CSV, preview errors, duplicate report; export round-trip preserves supported fields. FR-06 PDF upload validates size/type, private download, async parsing status; reader and highlights persist after reload. FR-07 assistant restricted to selected sources, every cited ID resolves, insufficient evidence explicit, missing provider graceful. FR-08 recommendations exclude saved seeds, record algorithm version and scope. FR-09 editor autosaves, preserves formatting and citation IDs, generates bibliography from actual metadata, handles concurrent revision conflicts. FR-10 registry swap test passes. V1 FR-11 graph edges have provenance; FR-12 extraction cells link evidence and support manual verification; FR-13 AI writing changes require acceptance; FR-14 export fidelity tested; FR-15 experiment run records reproducibility metadata. V2 evidence labels must be validated against annotated data before presenting as reliable.

## 6. Nonfunctional requirements

Security: CSRF, XSS-safe editor rendering, CSP, upload limits, content sniffing, private signed or authorized file access, SSRF protection on remote fetching (allowlisted hosts, block private IPs/redirects), no secrets in git/logs, dependency scanning, rate limits, account deletion. Privacy: least privilege, explicit external AI consent, export/delete private content and derived chunks, retention policy; no cross-tenant retrieval. Reliability: idempotent jobs, bounded retries, failed-job visibility, backup/restore rehearsal. Performance provisional targets: local search p95 <=2s on 10k corpus, 5 concurrent users; cached metadata API p95 <=500ms excluding external calls; UI interaction responsive; measure on documented hardware, not promise external latency. Accessibility WCAG 2.2 AA target, keyboard and contrast checks. Localization English first. Reproducibility: dataset hashes, split IDs, code commit, algorithm/model versions, config, seed, environment, metrics and runtime; no test-set tuning. Observability structured logs, request IDs, job duration and provider budget metrics. No telemetry containing private text by default.

## 7. Step-by-step implementation gates

### Phase 0 — Repository and feasibility audit (START HERE)
1. Inspect git status/tree, existing files, dependencies and available hardware; do not overwrite.
2. Verify current official competitor docs and provider terms/limits; build capability matrix with source links and dates; identify unavailable features.
3. Validate stack compatibility, licenses, local memory/disk constraints, editor and PDF libraries, data-source access. Estimate external costs; default to zero paid spend.
4. Create docs/PRODUCT.md, REQUIREMENTS.md, COMPETITORS.md, ARCHITECTURE.md, ERD.md, API.md, DESIGN.md, ROADMAP.md, DECISIONS.md, STATUS.md; record proposed vs approved decisions. Include Mermaid ERD and module dependency graph.
5. Report blockers, assumptions, exact commands planned, and phase scope. STOP for owner approval. No application implementation in Phase 0.

### Phase 1 — Design prototype and shell
1. Create design tokens, component inventory, responsive layouts and navigation map. Produce mockups of overview, discover, library, reader, writing workspace and graph/review future screens.
2. Build isolated frontend prototype with explicitly labelled fixture data; no real API claims. Implement shell, themes, i18n, buttons/forms/tables/drawers/dialogs/toasts/skeletons/empty/error states.
3. Test keyboard navigation, contrast and responsive widths. Capture light/dark screenshots of six core screens and tablet layout. Review against design spec. STOP for visual approval before full backend work.

### Phase 2 — Foundation and identity
1. Set up backend/frontend, Compose, environment example, migrations, health checks, CI checks, lint/format/typecheck.
2. Implement users/workspaces/projects, auth, authorization, API schema and frontend integration.
3. Test registration/login/logout, CSRF, private project isolation, archive, refresh/deep links. Remove fixture dashboard counts. Gate: reproducible fresh install and real project workflow.

### Phase 3 — Scientific metadata and search
1. Implement canonical paper schema, identifiers, provenance, dedup and provider interface.
2. Add OpenAlex adapter with budget/cache/retry; fixture contract tests plus optional live smoke test. Add local CSV import and FTS index. Add DOI enrichment only after validation.
3. Implement Discover and Paper Details, filters, pagination, URL state, preview, loading/error/empty cases. Test real metadata and missing fields. Gate: search works without LLM; no invented results.

### Phase 4 — Library and notes (MVP-A gate)
1. Implement library/project membership, collections, tags, reading status, notes, bulk operations.
2. Implement BibTeX/RIS import/export with preview, duplicate handling and round-trip tests.
3. Integrate save actions from Discover, library layout and project detail. Gate: find → save → organize → export persists after reload; isolation tests pass.

### Phase 5 — PDF reading
1. Implement private upload/storage, file validation, checksum and authorized serving.
2. Add Celery parsing, status/retry, page-aware chunks and provenance; handle scans explicitly without pretending OCR succeeded.
3. Integrate PDF.js, page/zoom/search, highlights, notes, source navigation. Gate: real PDF read/annotate/reopen; failed parse visible; cross-user file access denied.

### Phase 6 — Algorithm layer and grounded assistant
1. Implement registry and retrieval/ranking/recommendation contracts; lexical baseline, optional local embedding model and pgvector; benchmark resource use before selecting model.
2. Implement seed-based recommendation baseline, version logging, deterministic tests, alternate algorithm swap test.
3. Implement source-scoped chat, provider configuration, consent, evidence validation, budget controls and prompt-injection tests. Gate: real provider smoke test if credentials supplied; otherwise explicitly mark AI integration unverified and use mocked tests only for contract coverage.

### Phase 7 — Writing workspace (MVP-B gate)
1. Integrate editor, outline, autosave/revision control, snapshots, document/source linkage.
2. Implement citation picker, stable citation nodes, APA/IEEE bibliography using vetted CSL tooling/styles; metadata correction; export basic Markdown/HTML with sanitized content.
3. Add explicit AI rewrite/outline suggestions only if grounded assistant works; accept/reject UI. Test document reload, citation integrity, conflict handling. Gate: complete project → discover → library → read → note → cite → document flow. Do not mark MVP complete if required AI live integration is unverified.

### Phase 8 — Literature review and exploration (V1)
1. Implement bounded citation graph with real edges, seed selection, list alternative, filters, graph save; semantic edges separate.
2. Add review matrix, screening inclusion/exclusion reasons, custom columns, extraction jobs with evidence and manual correction, CSV export.
3. Add corpus analytics, topic modeling only with sufficient data, planner and monitoring with opt-in and quotas. Gate each feature separately; no synthetic data in production.

### Phase 9 — Advanced writing and Algorithm Lab (V1)
1. Add section prompts, source-aware autocomplete with debounce/cancel/accept/reject, proofreading preview, version history UI.
2. Add DOCX/LaTeX export, equations and tables; verify sample files and citation formatting. Do not promise lossless Word import until tested.
3. Add experiment registry, immutable snapshots, baseline comparisons, run artifacts and metrics; separate research runs from production. Gate: reproducible run with documented dataset and config; export results.

### Phase 10 — Scientific integration and advanced features (V2)
1. Obtain approved algorithm contract and evidence of evaluation from independent research stream; review licenses and reproducibility.
2. Register candidate behind feature flag; compare on held-out data against strong baselines, report latency and uncertainty; no automatic promotion.
3. Add evidence/contradiction and gap-hypothesis workflows only with available evidence, evaluation and explicit limitations. Add collaboration, advanced review, browser extension only after owner prioritization.

### Phase 11 — Release readiness
Run full regression, security checks, accessibility checks, load benchmark, backup/restore, clean install, migration rehearsal, user acceptance with real thesis workflow. Document deployment and rollback. Public deployment only after explicit approval. Local deployment can be the initial deliverable.

## 8. Testing and review protocol

Every phase: unit tests for domain logic; integration tests for DB/API/jobs; provider contract tests with recorded or synthetic fixtures clearly labelled; Playwright for critical flows; visual screenshots for UI changes. Test two-user isolation, empty/loading/error/offline states, retries, invalid inputs, duplicate records, deletion and recovery. AI evaluation: citation validity, evidence relevance, unsupported claims, abstention, latency/cost; retrieval evaluation: Recall@k, nDCG@k, MRR where labels support them. Use fixed evaluation sets and report limitations. No arbitrary quality score presented as measured.

Definition of done: acceptance criteria met; tests actually executed and reported; lint/typecheck; migration reviewed; no secrets; documentation updated; screenshots reviewed; known issues recorded; owner approval. If blocked, explain what works, what does not, exact missing input and safe next action. Never silently substitute fake functionality.

## 9. Phase handoff template

- Phase and goal
- Implemented features and changed files
- Decisions/assumptions and deviations
- Commands run and actual results
- Screenshots and reproduction steps
- Security/data/license checks
- Known defects and blockers
- Next phase proposal
- STOP for approval

## 10. First instruction to Claude Code

Read this entire plan. Execute Phase 0 only. Do not start application coding until the owner approves the audit. Preserve existing research work. Ask questions only for genuinely blocking decisions; propose a safe default for each. Return a concise audit, documentation paths, verified dependencies/constraints and a proposed Phase 1 scope. Update docs/STATUS.md at every gate.
