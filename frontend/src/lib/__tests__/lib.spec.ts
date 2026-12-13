import { describe, expect, it } from 'vitest'
import { resolveTheme } from '@/lib/theme'
import { shortAuthors } from '@/lib/utils'
import { missingFields, papers, library, paperById } from '@/lib/prototype'
import en from '@/locales/en'

describe('theme', () => {
  it('resolves system mode from media preference', () => {
    expect(resolveTheme('system', true)).toBe('dark')
    expect(resolveTheme('system', false)).toBe('light')
    expect(resolveTheme('light', true)).toBe('light')
  })
})

describe('utils', () => {
  it('shortens long author lists', () => {
    expect(shortAuthors(['A', 'B', 'C', 'D', 'E'])).toBe('A, B, C +2')
    expect(shortAuthors(['A'])).toBe('A')
    expect(shortAuthors([])).toBe('')
  })
})

describe('prototype fixtures', () => {
  it('uses real arXiv records with no invented DOI, venue or citation counts', () => {
    expect(papers.length).toBe(28)
    for (const p of papers) {
      expect(p.arxivId).toMatch(/^\d{4}\.\d{4,5}$/)
      expect(p.doi).toBeNull()
      expect(p.citedBy).toBeNull()
      expect(missingFields(p)).toEqual(expect.arrayContaining(['DOI', 'venue', 'citation count']))
    }
  })
  it('library items all reference existing papers', () => {
    for (const l of library) expect(paperById(l.paperId)).toBeDefined()
  })
})

describe('i18n', () => {
  it('has the prototype label', () => {
    expect(en.app.prototype).toBe('Prototype data')
  })
})
