/**
 * Prototype fixtures for the Phase 1 design review.
 * Papers: 28 real records from the owner's arXiv corpus (arxiv-similar-paper-retrieval, MIT, May 2026).
 * Everything else (projects, collections, notes, reading status, documents) is invented and must be
 * shown with the "Prototype data" badge. Removed in Phase 2+ when real APIs exist.
 */
import papersJson from '@/fixtures/papers.json'

export interface Paper {
  id: string
  arxivId: string
  title: string
  authors: string[]
  year: number
  published: string
  venue: string | null
  doi: string | null
  primaryCategory: string
  categories: string[]
  abstract: string | null
  pdfUrl: string
  absUrl: string
  source: string
  citedBy: number | null
}

export type ReadingStatus = 'to_read' | 'reading' | 'read'

export interface LibraryItem { paperId: string; status: ReadingStatus; collectionIds: string[]; tags: string[]; addedAt: string }
export interface Collection { id: string; name: string; parentId: string | null }
export interface Project { id: string; title: string; question: string; status: 'active' | 'archived'; updatedAt: string; paperIds: string[] }
export interface Note { id: string; projectId: string | null; paperId: string | null; body: string; updatedAt: string }
export interface DocumentSummary { id: string; projectId: string; title: string; updatedAt: string; words: number }

export const papers: Paper[] = papersJson as Paper[]
export const paperById = (id: string): Paper | undefined => papers.find((p) => p.id === id)

export const projects: Project[] = [
  { id: 'pr1', title: 'Citation recommendation for thesis', question: 'Does combining text similarity with citation-graph propagation improve must-cite recall for new manuscripts?', status: 'active', updatedAt: '2026-12-13', paperIds: ['p01', 'p02', 'p03', 'p04', 'p09', 'p10'] },
  { id: 'pr2', title: 'LLM agents in software engineering', question: 'How are LLM agents evaluated on real repository tasks?', status: 'active', updatedAt: '2026-12-10', paperIds: ['p25', 'p26', 'p27'] },
  { id: 'pr3', title: 'Course project: HCI study', question: 'What interaction patterns help users trust AI summaries?', status: 'archived', updatedAt: '2026-11-02', paperIds: ['p21', 'p22'] },
]

export const collections: Collection[] = [
  { id: 'c1', name: 'Thesis', parentId: null },
  { id: 'c2', name: 'Retrieval baselines', parentId: 'c1' },
  { id: 'c3', name: 'Graph methods', parentId: 'c1' },
  { id: 'c4', name: 'LLM evaluation', parentId: null },
  { id: 'c5', name: 'To cite in paper 2', parentId: null },
]

const statuses: ReadingStatus[] = ['to_read', 'reading', 'read']
export const library: LibraryItem[] = papers.slice(0, 22).map((p, i) => ({
  paperId: p.id,
  status: statuses[i % 3]!,
  collectionIds: i < 4 ? ['c1', 'c2'] : i < 8 ? ['c3'] : i < 12 ? ['c4'] : i % 5 === 0 ? ['c5'] : [],
  tags: i % 4 === 0 ? ['must-cite'] : i % 4 === 1 ? ['method'] : i % 4 === 2 ? ['dataset'] : [],
  addedAt: `2026-12-${String(13 - (i % 12)).padStart(2, '0')}`,
}))

export const notes: Note[] = [
  { id: 'n1', projectId: 'pr1', paperId: 'p01', body: 'Plan-guided retrieval: compare their fusion step with our RRF channel.', updatedAt: '2026-12-13' },
  { id: 'n2', projectId: 'pr1', paperId: 'p03', body: 'Sparse coding replaces k-means for multi-vector retrieval — check latency table.', updatedAt: '2026-12-12' },
  { id: 'n3', projectId: 'pr2', paperId: null, body: 'Collect benchmarks that use real repositories, not synthetic tasks.', updatedAt: '2026-12-10' },
]

export const documents: DocumentSummary[] = [
  { id: 'd1', projectId: 'pr1', title: 'Paper 2 — Related work draft', updatedAt: '2026-12-13', words: 1840 },
  { id: 'd2', projectId: 'pr2', title: 'Literature notes: agent benchmarks', updatedAt: '2026-12-09', words: 620 },
]

/** Which metadata fields are missing, for honest "Unknown" rendering. */
export function missingFields(p: Paper): string[] {
  const m: string[] = []
  if (!p.doi) m.push('DOI')
  if (!p.venue) m.push('venue')
  if (p.citedBy === null) m.push('citation count')
  if (!p.abstract) m.push('abstract')
  return m
}
