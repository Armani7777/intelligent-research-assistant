import { describe, expect, it } from 'vitest'
import { markTerms } from '../algorithms'

describe('markTerms', () => {
  it('marks whole query words case-insensitively and keeps all text', () => {
    const parts = markTerms('Graph propagation and GRAPH recall', 'graph recall')
    expect(parts.map((p) => p.t).join('')).toBe('Graph propagation and GRAPH recall')
    expect(parts.filter((p) => p.hit).map((p) => p.t)).toEqual(['Graph', 'GRAPH', 'recall'])
  })
  it('treats regex characters in the query as text', () => {
    expect(markTerms('a (b) c', '(b)+')).toEqual([{ t: 'a (b) c', hit: false }])
  })
})
