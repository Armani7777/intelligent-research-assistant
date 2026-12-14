import { describe, expect, it } from 'vitest'
import { filterGraph, layout, type GraphNode } from '@/lib/graphs'

describe('citation graph helpers', () => {
  const n = (id: string, relation: GraphNode['relation'], year: number | null, cites: number | null, lib = false): GraphNode =>
    ({ paper_id: id, title: id, authors: [], authors_total: 0, year, venue: '', cited_by_count: cites, relation, library_item_id: lib ? `i-${id}` : null })
  const nodes = [n('s', 'seed', 2020, 100), n('r1', 'reference', 2018, 5000, true), n('r2', 'reference', 2019, 3), n('c1', 'citation', 2022, 40), n('c2', 'citation', null, null)]
  const edges = [{ source: 's', target: 'r1', kind: 'cites' as const }, { source: 'c1', target: 's', kind: 'cites' as const }, { source: 'c1', target: 'r2', kind: 'cites' as const }]
  const all = { yearFrom: null, yearTo: null, minCitations: 0, relations: ['reference', 'citation'] as GraphNode['relation'][], onlyLibrary: false }

  it('keeps the seed and drops edges to hidden nodes', () => {
    const f = filterGraph(nodes, edges, { ...all, minCitations: 10 })
    expect(f.nodes.map((x) => x.paper_id)).toEqual(['s', 'r1', 'c1'])
    expect(f.edges).toHaveLength(2)
    expect(filterGraph(nodes, edges, { ...all, onlyLibrary: true }).nodes.map((x) => x.paper_id)).toEqual(['s', 'r1'])
    expect(filterGraph(nodes, edges, { ...all, yearFrom: 2021 }).nodes.map((x) => x.paper_id)).toEqual(['s', 'c1'])
    expect(filterGraph(nodes, edges, { ...all, relations: ['citation'] }).nodes.map((x) => x.paper_id)).toEqual(['s', 'c1', 'c2'])
  })

  it('places references left, citations right, seed in the centre, deterministically', () => {
    const p = layout(nodes, 800, 560)
    const at = (id: string) => p.find((x) => x.node.paper_id === id)!
    expect(at('s')).toMatchObject({ x: 400, y: 280 })
    expect(at('r1').x).toBeLessThan(400)
    expect(at('r2').x).toBeLessThan(400)
    expect(at('c1').x).toBeGreaterThan(400)
    expect(at('r1').y).toBeLessThan(at('r2').y) // older reference higher up
    expect(at('r1').r).toBeGreaterThan(at('r2').r)
    expect(layout(nodes, 800, 560)).toEqual(p)
  })
})
