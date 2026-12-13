import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, unwrap } from '@/lib/api/client'
import type { components, operations } from '@/lib/api/schema'

export type LibraryItem = components['schemas']['LibraryItem']
export type Collection = components['schemas']['Collection']
export type Tag = components['schemas']['Tag']
export type Note = components['schemas']['Note']
export type ReadingStatus = components['schemas']['ReadingStatusEnum']
export type ImportPreview = components['schemas']['ImportPreviewResponse']
export type ImportReport = components['schemas']['ImportReport']
export type ItemQuery = NonNullable<operations['library_items_list']['parameters']['query']>
export type BulkAction = components['schemas']['BulkActionRequest']['action']
export type ExportFormat = 'bibtex' | 'ris' | 'csv'

export const READING_STATUSES: ReadingStatus[] = ['to_read', 'reading', 'read']

export async function listItems(query: ItemQuery) {
  return unwrap(await api.GET('/api/v1/library/items', { params: { query } }))
}
export async function getItem(id: string) {
  return unwrap(await api.GET('/api/v1/library/items/{id}', { params: { path: { id } } }))
}
export async function savePaper(body: { paper_id: string; project_id?: string | null; collection_id?: string | null }) {
  return unwrap(await api.POST('/api/v1/library/items', { body }))
}
export async function bulkSave(body: { paper_ids: string[]; project_id?: string | null; collection_id?: string | null }) {
  return unwrap(await api.POST('/api/v1/library/items/bulk-save', { body }))
}
export async function updateItem(id: string, body: components['schemas']['PatchedItemPatchRequest']) {
  return unwrap(await api.PATCH('/api/v1/library/items/{id}', { params: { path: { id } }, body }))
}
export async function deleteItem(id: string) {
  unwrap(await api.DELETE('/api/v1/library/items/{id}', { params: { path: { id } } }))
}
export async function bulkAction(item_ids: string[], action: BulkAction, value = '') {
  return unwrap(await api.POST('/api/v1/library/items/bulk', { body: { item_ids, action, value } }))
}
export async function librarySummary() {
  return unwrap(await api.GET('/api/v1/library/summary'))
}

export async function listCollections() {
  return unwrap(await api.GET('/api/v1/library/collections'))
}
export async function createCollection(name: string, parent_id: string | null = null) {
  return unwrap(await api.POST('/api/v1/library/collections', { body: { name, parent_id } }))
}
export async function renameCollection(id: string, name: string) {
  return unwrap(await api.PATCH('/api/v1/library/collections/{id}', { params: { path: { id } }, body: { name } }))
}
export async function deleteCollection(id: string) {
  unwrap(await api.DELETE('/api/v1/library/collections/{id}', { params: { path: { id } } }))
}
export async function listTags() {
  return unwrap(await api.GET('/api/v1/library/tags'))
}

export async function listNotes(query: { project?: string; library_item?: string } = {}) {
  return unwrap(await api.GET('/api/v1/notes', { params: { query } }))
}
export async function createNote(body: { title?: string; body: string; project_id?: string | null; library_item_id?: string | null }) {
  return unwrap(await api.POST('/api/v1/notes', { body: { title: '', ...body } }))
}
export async function updateNote(id: string, body: { title?: string; body?: string }) {
  return unwrap(await api.PATCH('/api/v1/notes/{id}', { params: { path: { id } }, body }))
}
export async function deleteNote(id: string) {
  unwrap(await api.DELETE('/api/v1/notes/{id}', { params: { path: { id } } }))
}

export async function previewImport(format: ExportFormat, filename: string, content: string) {
  return unwrap(await api.POST('/api/v1/library/imports', { body: { format, filename, content } }))
}
export async function commitImport(id: string, body: { skip?: number[]; project_id?: string | null; collection_id?: string | null }) {
  return unwrap(await api.POST('/api/v1/library/imports/{id}/commit', { params: { path: { id } }, body }))
}

/** Export URL for a plain link download (session cookie is sent; GET needs no CSRF). */
export function exportUrl(format: ExportFormat, filter: { ids?: string[]; collection?: string; tag?: string; project?: string } = {}): string {
  const q = new URLSearchParams({ format })
  if (filter.ids?.length) q.set('ids', filter.ids.join(','))
  if (filter.collection) q.set('collection', filter.collection)
  if (filter.tag) q.set('tag', filter.tag)
  if (filter.project) q.set('project', filter.project)
  return `/api/v1/library/export?${q}`
}

export function formatFromFilename(name: string): ExportFormat | null {
  const ext = name.toLowerCase().split('.').pop()
  return ext === 'bib' || ext === 'bibtex' ? 'bibtex' : ext === 'ris' ? 'ris' : ext === 'csv' ? 'csv' : null
}

/** Collections and tags for the sidebar tree and pickers; refreshed after any change. */
export const useLibraryStore = defineStore('library', () => {
  const collections = ref<Collection[]>([])
  const tags = ref<Tag[]>([])
  const version = ref(0) // bumped whenever library contents change, so open pages can refetch
  async function refresh() {
    ;[collections.value, tags.value] = await Promise.all([listCollections(), listTags()])
  }
  function changed() {
    version.value++
    void refresh()
  }
  return { collections, tags, version, refresh, changed }
})
