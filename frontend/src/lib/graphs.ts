import { api, unwrap } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type Graph = components['schemas']['Graph']
export type GraphNode = components['schemas']['GraphNode']
export type GraphEdge = components['schemas']['GraphEdge']
export type SavedGraph = components['schemas']['SavedGraph']
export type SavedGraphSummary = components['schemas']['SavedGraphSummary']
export type Direction = 'both' | 'references' | 'citations'
export type Relation = GraphNode['relation']

export async function buildGraph(body: { seed_item_id: string; direction: Direction; limit: number }) {
  return unwrap(await api.POST('/api/v1/graphs/build', { body }))
}
export async function listGraphs(project?: string) {
  return unwrap(await api.GET('/api/v1/graphs', { params: { query: project ? { project } : {} } }))
}
export async function getGraph(id: string) {
  return unwrap(await api.GET('/api/v1/graphs/{id}', { params: { path: { id } } }))
}
export async function saveGraph(projectId: string, body: { title: string; seed_item_id: string; direction: Direction; limit: number; nodes: { paper_id: string; relation: Relation }[] }) {
  return unwrap(await api.POST('/api/v1/projects/{project_id}/graphs', { params: { path: { project_id: projectId } }, body }))
}
export async function deleteGraph(id: string) {
  unwrap(await api.DELETE('/api/v1/graphs/{id}', { params: { path: { id } } }))
}

export interface GraphFilter { yearFrom: number | null; yearTo: number | null; minCitations: number; relations: Relation[]; onlyLibrary: boolean }

/** Client-side filter; the seed always stays. Edges are kept only between visible nodes. */
export function filterGraph(nodes: GraphNode[], edges: GraphEdge[], f: GraphFilter) {
  const keep = nodes.filter((n) => n.relation === 'seed' || (
    f.relations.includes(n.relation)
    && (f.yearFrom === null || (n.year ?? -Infinity) >= f.yearFrom)
    && (f.yearTo === null || (n.year ?? Infinity) <= f.yearTo)
    && (n.cited_by_count ?? 0) >= f.minCitations
    && (!f.onlyLibrary || !!n.library_item_id)
  ))
  const ids = new Set(keep.map((n) => n.paper_id))
  return { nodes: keep, edges: edges.filter((e) => ids.has(e.source) && ids.has(e.target)) }
}

export interface Placed { node: GraphNode; x: number; y: number; r: number }

/**
 * Deterministic layout: seed in the centre, references on the left half-circle, citing papers on the right,
 * each side ordered by year (oldest at the top). Radius grows with log(citations).
 */
export function layout(nodes: GraphNode[], w = 800, h = 560): Placed[] {
  const cx = w / 2
  const cy = h / 2
  const R = Math.min(w * 0.42, h * 0.44)
  const radius = (n: GraphNode) => 5 + Math.min(9, Math.log10((n.cited_by_count ?? 0) + 1) * 2.2)
  const side = (rel: Relation, from: number, to: number) => {
    const list = nodes.filter((n) => n.relation === rel).sort((a, b) => (a.year ?? 0) - (b.year ?? 0) || a.title.localeCompare(b.title))
    return list.map((node, i) => {
      const t = list.length === 1 ? 0.5 : i / (list.length - 1)
      const a = from + (to - from) * t
      return { node, x: cx + Math.cos(a) * R, y: cy + Math.sin(a) * R, r: radius(node) }
    })
  }
  const seed = nodes.find((n) => n.relation === 'seed')
  return [
    ...(seed ? [{ node: seed, x: cx, y: cy, r: 16 }] : []),
    // Angles in SVG space (y down): references from 260° (top-left) round to 100° (bottom-left).
    ...side('reference', (260 * Math.PI) / 180, (100 * Math.PI) / 180),
    ...side('citation', (-80 * Math.PI) / 180, (80 * Math.PI) / 180),
  ]
}
