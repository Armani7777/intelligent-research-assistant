import { api, ApiError, unwrap } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type Doc = components['schemas']['Document']
export type DocSummary = components['schemas']['DocumentSummary']
export type Snapshot = components['schemas']['Snapshot']
export type SnapshotDetail = components['schemas']['SnapshotDetail']
export type Bibliography = components['schemas']['Bibliography']
export type CitationStyle = components['schemas']['CitationStyleEnum']
export type CslFields = components['schemas']['CslFieldsRequest']
export type CitationMetadata = components['schemas']['CitationMetadata']
export type ExportFormat = 'markdown' | 'html'

export const STYLES: { value: CitationStyle; label: string }[] = [
  { value: 'apa', label: 'APA 7th' },
  { value: 'ieee', label: 'IEEE' },
]

/** Citation node attributes as stored in the ProseMirror JSON (see docs/API.md, Phase 7). */
export interface CitationAttrs { id: string; items: { item_id: string; locator: string }[] }

export async function listDocuments(project?: string) {
  return unwrap(await api.GET('/api/v1/documents', { params: { query: project ? { project } : {} } }))
}
export async function createDocument(projectId: string, title: string, citation_style: CitationStyle = 'apa') {
  return unwrap(await api.POST('/api/v1/projects/{project_id}/documents', { params: { path: { project_id: projectId } }, body: { title, citation_style } }))
}
export async function getDocument(id: string) {
  return unwrap(await api.GET('/api/v1/documents/{id}', { params: { path: { id } } }))
}
export async function deleteDocument(id: string) {
  unwrap(await api.DELETE('/api/v1/documents/{id}', { params: { path: { id } } }))
}

export interface SavePatch { title?: string; content?: unknown; citation_style?: CitationStyle }
export type SaveResult = { ok: true; doc: DocSummary } | { ok: false; conflict: number }

/** Compare-and-set save. A 409 is returned as a value (it is an expected outcome), other errors throw. */
export async function saveDocument(id: string, baseRevision: number, patch: SavePatch, keepMine = false): Promise<SaveResult> {
  try {
    const doc = unwrap(await api.PATCH('/api/v1/documents/{id}', {
      params: { path: { id } },
      body: { base_revision: baseRevision, ...patch, ...(keepMine ? { keep_mine: true } : {}) } as components['schemas']['PatchedDocumentPatchRequest'],
    }))
    return { ok: true, doc }
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && e.body.code === 'revision_conflict') {
      return { ok: false, conflict: Number(e.body.fields.current_revision?.[0] ?? 0) }
    }
    throw e
  }
}

export async function listSnapshots(docId: string) {
  return unwrap(await api.GET('/api/v1/documents/{id}/snapshots', { params: { path: { id: docId } } }))
}
export async function createSnapshot(docId: string, label = '') {
  return unwrap(await api.POST('/api/v1/documents/{id}/snapshots', { params: { path: { id: docId } }, body: { label } }))
}
export async function getSnapshot(id: string) {
  return unwrap(await api.GET('/api/v1/snapshots/{id}', { params: { path: { id } } }))
}
export async function restoreSnapshot(id: string, baseRevision: number) {
  return unwrap(await api.POST('/api/v1/snapshots/{id}/restore', { params: { path: { id } }, body: { base_revision: baseRevision } }))
}
export async function getBibliography(docId: string, style?: CitationStyle) {
  return unwrap(await api.GET('/api/v1/documents/{id}/bibliography', { params: { path: { id: docId }, query: style ? { style } : {} } }))
}
export async function getCitationMetadata(itemId: string) {
  return unwrap(await api.GET('/api/v1/library/items/{item_id}/citation-metadata', { params: { path: { item_id: itemId } } }))
}
export async function putCitationMetadata(itemId: string, overrides: CslFields) {
  return unwrap(await api.PUT('/api/v1/library/items/{item_id}/citation-metadata', { params: { path: { item_id: itemId } }, body: { overrides } }))
}
export function exportUrl(docId: string, format: ExportFormat, style: CitationStyle) {
  return `/api/v1/documents/${docId}/export?${new URLSearchParams({ format, style })}`
}

/** Headings of a ProseMirror doc, for the outline. `pos` is filled in by the editor. */
export interface OutlineEntry { level: number; text: string; pos: number }
