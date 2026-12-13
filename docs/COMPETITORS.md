# Competitor capability matrix

Checked 2026-12-13. **Verification level:** `O` = read on the vendor's own documentation/pricing page; `T` = third-party source only (treat as unverified until checked on the vendor site); `K` = general knowledge, not re-verified. This is a specialization map, not a feature-by-feature audit of paid plans. We do not scrape proprietary services or reuse their branding.

| Product | Capability we adopt | Pricing / limits found | Level | Source (retrieved) | Our release |
|---|---|---|---|---|---|
| Elicit | Research-question search, summaries, extraction table with columns, reports, guided systematic review (search → screening → extraction → report), alerts, CSV/BIB/RIS export | Free: unlimited search, 2 reports/mo, 2 extraction columns. Plus $12/mo: 5 cols. Pro $49/mo: 20 cols, systematic reviews, 10 alerts. Team $79/seat | O | https://support.elicit.com/en/articles/8670209 (2026-12-13) | MVP search; V1 matrix/screening |
| Jenni AI | Rich editor, AI autocomplete, section prompts, AI chat/edit/review, citations, version history, equations, collaboration, Word/LaTeX export, Word import | Free plan: 10 PDF uploads, 25 MB, 150 pages/file | O | https://docs.jenni.ai/docs/ ; https://help.jenni.ai/docs/research/library/ (2026-12-08 copy) | MVP basic editor; V1 AI writing/export; V2 review |
| Jenni AI library | PDF/BibTeX/RIS import, DOI/PMID/ISBN add, nested collections (multi-membership), deleting a collection keeps sources, metadata correction drives citations, BibTeX/RIS export, sources without PDF citable but not chat-able | — | O | same | MVP (adopt the "source without PDF is citable but not grounded" rule) |
| SciSpace | PDF reading with explanation and source chat, literature review agents | Plans exist; numbers not verified | T | https://scispace.com/compare/chatpdf ; Capterra listing | MVP reader + grounded chat |
| Zotero | Collections, tags, notes, metadata editing, BibTeX/RIS, dedup | Free / storage paid | K | zotero.org (AGPL: **do not copy code**) | MVP |
| ResearchRabbit | Seed-based recommendations, citation/similarity network | Free: 50 inputs, 1 project; RR+ ~$10–12.50/mo | T | costbench.com comparison (sources ~5 months old) | V1 |
| Litmaps | Citation map, monitoring/alerts, Zotero sync | Free: 20 inputs; Pro ~$12.50–13/mo; academic ~$2.50 | T | costbench.com comparison | V1 monitoring |
| Connected Papers | Similarity graph from one seed | Free tier limited graphs | T | costbench.com | V1 |
| Consensus / Scite | Claim-level evidence synthesis, supporting/contrasting citation context | Paid tiers | T | aicomparison.ai, paperguide.ai | V2, only with validated labels |
| NotebookLM | Explicit source selection, grounded answers with inline citations | Free tier | K | — | MVP (scope selector, no silent expansion) |
| Rayyan | Screening decisions, exclusion reasons, blinding, audit trail | Free tier | K | — | V1 |
| Scholarcy | Structured summaries | Paid | K | — | V1 |
| Paperpal / Overleaf | Language editing, LaTeX, equations | Paid tiers | K | — | V1/V2 |

## Data providers (the "competitors" we actually depend on)

| Provider | Access | Cost / limits (verified) | Licence | Decision |
|---|---|---|---|---|
| OpenAlex | REST, **API key required** | Free key: $1/day, resets 00:00 UTC; new accounts throttled to $0.10 per 5 min at first. Singleton free; list+filter $0.0001; search $0.001 (~1,000/day); search+rerank $0.002; semantic search $0.001; PDF content download $0.01 (~100/day). No key: $0.10/day | CC0 | **Primary provider (Phase 3)**. Budget meter in UI. |
| Crossref | REST | Public pool 5 req, concurrency 1; polite (`mailto`) 10 req, concurrency 3; Plus (paid) 150. Read real values from `x-rate-limit-*` headers. 429 = throttled, 403 = blocked | Metadata facts, mostly open | DOI enrichment (Phase 3, after validation) |
| arXiv API | Atom feed | ≤1 request / 3 s, one connection, across all machines | Metadata CC0; e-prints copyrighted — **no re-hosting** unless licence allows | Adapter after OpenAlex; link to abstract page; PDFs only via user upload or licence-checked OA |
| Semantic Scholar | REST | Unauthenticated: shared 1000 RPS pool, throttled; key: 1 RPS introductory. Our pilot got empty responses without a key | Internal non-commercial use; public display needs S2 name + logo + `utm_source=api` backlink; no redistribution | V1 recommendations/graph behind owner-supplied key |
| Europe PMC, DataCite | REST | Responded in stage-6 pilot (no key) | Varies | Candidates for V1 (biomed, datasets) |

Sources: https://help.openalex.org/access/pricing/ (copy 2026-11-15), https://help.openalex.org/access/example-costs/ (copy 2026-11-19), https://crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/ (copy 2026-10-27), https://info.arxiv.org/help/api/tou.html (copy 2026-12-12), https://semanticscholar.org/product/api (copy 2026-12-12), https://api.semanticscholar.org/license (copy 2026-12-12).

## Gaps we cannot match at $0 (record, do not fake)

- Proprietary full-text corpora (SciSpace, Elicit full-text search) → we only have OA PDFs and user uploads.
- Scite-style citation-statement classification at scale → needs licensed full text; V2 only on user-uploaded/OA text, validated on annotated data.
- OCR for scanned PDFs → not in MVP; reader states "scan, no text layer".
