# Logical data model (ERD)

Logical model, to be refined before each phase's migrations. Conventions: UUID public ids, `created_at`/`updated_at` on every table, `workspace_id` on every private table. Public metadata (Paper, Author, identifiers, citation edges) is shared across users; files, chunks, notes, annotations, chats and documents never are.

```mermaid
erDiagram
  User ||--|| Workspace : owns
  Workspace ||--o{ Project : has
  Workspace ||--o{ LibraryItem : has
  Workspace ||--o{ Collection : has
  Workspace ||--o{ Tag : has
  Workspace ||--o{ FileAsset : stores
  Workspace ||--o{ Note : has
  Workspace ||--o{ Conversation : has
  Workspace ||--o{ Document : has

  Paper ||--o{ PaperIdentifier : "doi/arxiv/openalex/pmid"
  Paper ||--o{ Authorship : has
  Author ||--o{ Authorship : writes
  Paper ||--o{ PaperSourceRecord : provenance
  Paper ||--o{ CitationEdge : cites
  Paper ||--o{ LibraryItem : saved_as

  LibraryItem ||--o{ ProjectPaper : in
  Project ||--o{ ProjectPaper : contains
  Collection ||--o{ Collection : parent
  Collection ||--o{ CollectionItem : contains
  LibraryItem ||--o{ CollectionItem : member
  LibraryItem ||--o{ LibraryTag : tagged
  Tag ||--o{ LibraryTag : applies

  LibraryItem ||--o{ PaperAttachment : has
  FileAsset ||--o{ PaperAttachment : attached
  FileAsset ||--o{ DocumentChunk : split_into
  FileAsset ||--o{ Annotation : annotated

  Project ||--o{ Note : optional
  Project ||--o{ Conversation : scoped
  Conversation ||--o{ Message : has
  Message ||--o{ EvidenceLink : cites
  DocumentChunk ||--o{ EvidenceLink : supports

  Project ||--o{ Document : has
  Document ||--o{ DocumentVersion : snapshots
  Document ||--o{ DocumentCitation : cites
  LibraryItem ||--o{ DocumentCitation : cited

  SearchRun }o--|| AlgorithmVersion : used
  Job }o--|| Workspace : runs_for
  AlgorithmVersion ||--o{ ExperimentRun : evaluated
  DatasetSnapshot ||--o{ ExperimentRun : on
  ExperimentRun ||--o{ MetricResult : produced
```

## Key constraints

| Table | Constraint / index |
|---|---|
| PaperIdentifier | `UNIQUE(scheme, value)`; DOI stored normalized (lower-case, no `https://doi.org/`) |
| Authorship | `UNIQUE(paper, position)` |
| PaperSourceRecord | `UNIQUE(provider, external_id)`; `raw` JSONB, `retrieved_at`, `licence` |
| CitationEdge | `UNIQUE(from_paper, to_paper, provider)` |
| LibraryItem | `UNIQUE(workspace, paper)`; `reading_status` enum |
| ProjectPaper | `UNIQUE(project, library_item)`; both must share workspace (checked in service + DB trigger or check in transaction) |
| Collection | `UNIQUE(workspace, parent, name)` |
| FileAsset | `UNIQUE(workspace, sha256)`; `processing_status` enum separate from `storage_key` presence |
| DocumentChunk | `(asset, page, char_start)`; `embedding vector(n)` + `embedding_model_version` (Phase 6) |
| Annotation | `page`, normalized geometry JSON (0–1 coordinates), `quote` |
| Document | `revision` integer for optimistic concurrency |
| DocumentCitation | stable `citation_id` (UUID) used inside editor JSON |
| Job | `idempotency_key UNIQUE`, `status`, `attempts`, `last_error` |
| Paper | `search_vector tsvector` GIN index (PostgreSQL FTS) |

## Deduplication rules

1. Exact identifier match (DOI → arXiv id → OpenAlex id → PMID) merges automatically.
2. Fuzzy matches (normalized title + first author + year ±1) create a **merge suggestion** for the user; never auto-merge.
3. Preprint and published versions are linked (`version_of`), never merged silently.
