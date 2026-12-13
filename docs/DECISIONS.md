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
