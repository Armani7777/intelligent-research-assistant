import { api, unwrap } from '@/lib/api/client'
import type { components, operations } from '@/lib/api/schema'

export type PaperSummary = components['schemas']['PaperSummary']
export type PaperDetail = components['schemas']['PaperDetail']
export type SearchResponse = components['schemas']['SearchResponse']
export type SearchParams = NonNullable<operations['papers_search_retrieve']['parameters']['query']>

export async function searchPapers(query: SearchParams): Promise<SearchResponse> {
  return unwrap(await api.GET('/api/v1/papers/search', { params: { query } }))
}
export async function getPaper(id: string): Promise<PaperDetail> {
  return unwrap(await api.GET('/api/v1/papers/{id}', { params: { path: { id } } }))
}

export const UUID_RX = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export function authorLine(p: { authors: string[]; authors_total: number }, max = 3): string {
  const shown = p.authors.slice(0, max).join(', ')
  const rest = p.authors_total - Math.min(max, p.authors.length)
  return rest > 0 ? `${shown} +${rest}` : shown
}
