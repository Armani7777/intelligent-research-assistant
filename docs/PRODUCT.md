# Product

**Intelligent Research Assistant (IRA)** — a desktop-first research workspace that carries one research question from discovery to a written, correctly cited document, with every AI statement traceable to a source.

## Users

| Persona | Main job | First release that serves it |
|---|---|---|
| Owner (pilot): master's student writing a thesis and IEEE papers | Find, save, read, cite, write | MVP-A/B |
| Doctoral student | Systematic review, screening, extraction | V1 |
| Researcher | Monitoring, evidence synthesis, experiments | V1/V2 |

Individual private workspaces first. Collaboration and billing later (V2+).

## Principles

1. **Real or absent.** No fake AI, fake citations, fabricated counts or mock-only features counted as done. Unknown metadata is shown as unknown.
2. **Grounded by construction.** Chat and writing aids see only sources the user selected; every cited id resolves to a real source and locator.
3. **$0 core.** Search, library, reading and writing work with no paid service and no AI key.
4. **Product integration is not scientific novelty.** Research algorithms enter only through the registry, with evidence, behind a flag.
5. **Privacy first.** Private files, notes, chats and documents never cross workspaces; nothing private goes to an external AI without explicit consent.

## Release boundaries

| Release | Contents |
|---|---|
| MVP-A | Account, projects, real metadata discovery (OpenAlex + local corpus), library, collections, tags, paper detail, BibTeX/RIS, basic notes |
| MVP-B | PDF upload/reader, highlights, grounded chat, basic recommendations, basic editor with real citations and bibliography |
| V1 | Citation graph, review matrix, screening, extraction, AI writing autocomplete/editing, DOCX/LaTeX export, analytics, planner, monitoring, experiment registry |
| V2 | Evidence/contradiction analysis, research-gap hypotheses, advanced writing review, collaboration, validated custom algorithms |

Owner may reprioritize; changes go to DECISIONS.md.

## Success measures for the pilot

- Owner completes the full thesis flow (project → discover → save → read → note → cite → document → export) on their own topic without leaving the tool for search or citation management.
- 0 unresolved citation ids in generated bibliographies.
- Search usable within the free OpenAlex budget for a normal working day (≤1,000 searches).
