import { api, unwrap } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type Review = components['schemas']['Review']
export type Entry = components['schemas']['Entry']
export type Column = components['schemas']['Column']
export type Cell = components['schemas']['Cell']
export type Decision = Entry['decision']
export type ColumnKind = Column['kind']
export interface Evidence { file_id: string; page: number; quote: string }

export const DECISIONS: Decision[] = ['pending', 'included', 'maybe', 'excluded']

export async function listReviews(project?: string) {
  return unwrap(await api.GET('/api/v1/reviews', { params: { query: project ? { project } : {} } }))
}
export async function createReview(projectId: string, body: { title: string; question?: string; criteria?: string }) {
  return unwrap(await api.POST('/api/v1/projects/{project_id}/reviews', { params: { path: { project_id: projectId } }, body }))
}
export async function getReview(id: string) {
  return unwrap(await api.GET('/api/v1/reviews/{id}', { params: { path: { id } } }))
}
export async function updateReview(id: string, body: { title?: string; question?: string; criteria?: string; exclusion_reasons?: string[] }) {
  return unwrap(await api.PATCH('/api/v1/reviews/{id}', { params: { path: { id } }, body }))
}
export async function deleteReview(id: string) {
  unwrap(await api.DELETE('/api/v1/reviews/{id}', { params: { path: { id } } }))
}
export async function listEntries(id: string, query: { decision?: Decision; q?: string } = {}) {
  return unwrap(await api.GET('/api/v1/reviews/{id}/entries', { params: { path: { id }, query } }))
}
export async function addEntries(id: string, body: { item_ids?: string[]; from_project?: boolean }) {
  return unwrap(await api.POST('/api/v1/reviews/{id}/entries', { params: { path: { id } }, body: { from_project: false, ...body } }))
}
export async function decide(entryId: string, body: { decision?: Decision; reason?: string; note?: string }) {
  return unwrap(await api.PATCH('/api/v1/review-entries/{id}', { params: { path: { id: entryId } }, body }))
}
export async function removeEntry(entryId: string) {
  unwrap(await api.DELETE('/api/v1/review-entries/{id}', { params: { path: { id: entryId } } }))
}
export async function listColumns(id: string) {
  return unwrap(await api.GET('/api/v1/reviews/{id}/columns', { params: { path: { id } } }))
}
export async function addColumn(id: string, body: { name: string; kind: ColumnKind; choices?: string[] }) {
  return unwrap(await api.POST('/api/v1/reviews/{id}/columns', { params: { path: { id } }, body }))
}
export async function updateColumn(id: string, body: { name?: string; kind?: ColumnKind; choices?: string[] }) {
  return unwrap(await api.PATCH('/api/v1/review-columns/{id}', { params: { path: { id } }, body: body as components['schemas']['PatchedColumnWriteRequest'] }))
}
export async function deleteColumn(id: string) {
  unwrap(await api.DELETE('/api/v1/review-columns/{id}', { params: { path: { id } } }))
}
/** Returns the stored cell, or null when the cell was cleared. */
export async function putCell(entryId: string, columnId: string, value: string, evidence: Evidence | null = null): Promise<Cell | null> {
  const r = await api.PUT('/api/v1/review-entries/{id}/cells/{column_id}', { params: { path: { id: entryId, column_id: columnId } }, body: { value, evidence } })
  if (r.response.status === 204) return null
  return unwrap(r)
}
export const exportUrl = (id: string) => `/api/v1/reviews/${id}/export?format=csv`
