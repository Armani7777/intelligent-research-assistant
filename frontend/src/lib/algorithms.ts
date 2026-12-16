import { api, unwrap } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type Passage = components['schemas']['Passage']
export type PassageResponse = components['schemas']['PassageResponse']
export type RecommendationResponse = components['schemas']['RecommendationResponse']

export async function searchPassages(query: { q: string; project?: string; item?: string; k?: number }) {
  return unwrap(await api.GET('/api/v1/retrieval/passages', { params: { query } }))
}
export async function recommend(body: { seed_item_ids?: string[]; project_id?: string; k?: number; algorithm?: string }) {
  return unwrap(await api.POST('/api/v1/recommendations', { body: { k: 20, ...body } }))
}
export type Algorithm = components['schemas']['Algorithm']
export async function listAlgorithms() {
  return unwrap(await api.GET('/api/v1/algorithms'))
}

/** Split text around case-insensitive occurrences of query words, for safe <mark> rendering (no v-html). */
export function markTerms(text: string, q: string): { t: string; hit: boolean }[] {
  const words = q.toLowerCase().split(/[^a-z0-9\-]+/i).filter((w) => w.length > 2)
  if (!words.length) return [{ t: text, hit: false }]
  const rx = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi')
  return text.split(rx).filter(Boolean).map((t) => ({ t, hit: words.includes(t.toLowerCase()) }))
}
