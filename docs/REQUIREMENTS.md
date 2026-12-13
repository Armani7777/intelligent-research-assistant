# Requirements

## Functional (acceptance criteria → planned test)

| ID | Release | Requirement | Acceptance test (to be automated) |
|---|---|---|---|
| FR-01 | MVP-A | Account isolation | Two users; user B gets 404 for A's project, library item, file, note, conversation, document, job ids (API test matrix over every private endpoint) |
| FR-02 | MVP-A | Project CRUD + archive/restore, persisted | API + Playwright: create, edit, archive with confirmation, reload, restore |
| FR-03 | MVP-A | Real search: normalized metadata, filters, pagination; provider failure visible | Contract tests on recorded OpenAlex fixtures (labelled), live smoke test with key; simulated 429/timeout shows error + retry |
| FR-04 | MVP-A | Save paper idempotently; collections and tags persist | Double save → one LibraryItem; reload keeps membership |
| FR-05 | MVP-A | Import BibTeX/RIS/CSV with preview, errors, duplicate report; export round-trip | Golden files: import → export → import equals on supported fields |
| FR-06 | MVP-B | PDF upload validated, private download, async parse status; highlights persist | Upload text PDF + scanned PDF + fake PDF; cross-user download 404 |
| FR-07 | MVP-B | Assistant restricted to selected sources; cited ids resolve; insufficient evidence explicit; missing provider graceful | Prompt-injection fixtures; citation validator unit tests; "no provider" UI test |
| FR-08 | MVP-B | Recommendations exclude saved seeds, record algorithm version + scope | Deterministic unit test, SearchRun row asserted |
| FR-09 | MVP-B | Editor autosave, formatting + citation ids preserved, bibliography from real metadata, revision conflicts | Reload test; stale revision → 409 + conflict UI |
| FR-10 | MVP-B | Algorithm registry swap without UI/API change | Toy ranker integration test |
| FR-11–15 | V1 | Graph provenance; extraction evidence + manual verification; AI writing needs acceptance; export fidelity; experiment reproducibility | Defined at Phase 8–9 |
| V2 | V2 | Evidence labels validated against annotated data before shown as reliable | Defined at Phase 10 |

## Non-functional

| Area | Requirement | How verified |
|---|---|---|
| Security | CSRF, XSS-safe editor rendering, CSP, upload limits + content sniffing, authorized file access, SSRF guard, no secrets in git/logs, rate limits, account deletion | Tests + `pip-audit`/`npm audit` in CI + manual checklist per phase |
| Privacy | Least privilege, explicit external-AI consent, export/delete of private content incl. derived chunks, no cross-tenant retrieval | Isolation test matrix, delete test checks chunks/embeddings gone |
| Reliability | Idempotent jobs, bounded retries, visible failures, backup/restore rehearsal | Job tests; Phase 11 rehearsal |
| Performance (provisional) | Local search p95 ≤ 2 s on 10k corpus with 5 concurrent users; cached metadata API p95 ≤ 500 ms (excl. external calls) | Benchmark on documented hardware (owner's 10k arXiv JSONL corpus) |
| Accessibility | WCAG 2.2 AA target: keyboard, focus, contrast, labels, reduced motion | axe + keyboard Playwright tests from Phase 1 |
| Localization | English first; all strings via i18n keys; locale-aware dates/numbers | Lint rule for raw strings in templates |
| Reproducibility | Dataset hashes, split ids, commit, versions, config, seed, env, metrics, runtime; no test-set tuning | Experiment record schema (Phase 9) |
| Observability | Structured JSON logs, request ids, job durations, provider budget metrics; no private text in telemetry | Log tests |
| Cost | $0 default; provider budget visible; AI caps enforced | Budget meter + cap tests |
