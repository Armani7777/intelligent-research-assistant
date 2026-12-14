import { api, ApiError, ensureCsrf, unwrap, type ApiErrorBody } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type PaperFile = components['schemas']['PaperFile']
export type Highlight = components['schemas']['Highlight']
export type HighlightColor = NonNullable<Highlight['color']>
export type FileSearchHit = components['schemas']['FileSearchHit']

export const HIGHLIGHT_COLORS: HighlightColor[] = ['yellow', 'green', 'blue', 'pink']
export const MAX_PDF_BYTES = 50 * 1024 * 1024
export const PENDING: PaperFile['status'][] = ['queued', 'processing']

export const contentUrl = (id: string) => `/api/v1/files/${id}/content`

export async function getFile(id: string) {
  return unwrap(await api.GET('/api/v1/files/{id}', { params: { path: { id } } }))
}
export async function listItemFiles(itemId: string) {
  return unwrap(await api.GET('/api/v1/library/items/{item_id}/files', { params: { path: { item_id: itemId } } }))
}
export async function deleteFile(id: string) {
  unwrap(await api.DELETE('/api/v1/files/{id}', { params: { path: { id } } }))
}
export async function reparseFile(id: string) {
  return unwrap(await api.POST('/api/v1/files/{id}/reparse', { params: { path: { id } } }))
}
export async function searchFile(id: string, q: string) {
  return unwrap(await api.GET('/api/v1/files/{id}/search', { params: { path: { id }, query: { q } } }))
}
export async function listHighlights(fileId: string) {
  return unwrap(await api.GET('/api/v1/files/{id}/highlights', { params: { path: { id: fileId } } }))
}
export async function createHighlight(fileId: string, body: { page: number; rects: number[][]; quote: string; color?: HighlightColor; comment?: string }) {
  return unwrap(await api.POST('/api/v1/files/{id}/highlights', { params: { path: { id: fileId } }, body: { comment: '', ...body } }))
}
export async function updateHighlight(id: string, body: { color?: HighlightColor; comment?: string }) {
  return unwrap(await api.PATCH('/api/v1/highlights/{id}', { params: { path: { id } }, body }))
}
export async function deleteHighlight(id: string) {
  unwrap(await api.DELETE('/api/v1/highlights/{id}', { params: { path: { id } } }))
}

/** Multipart upload with the CSRF header (openapi-fetch would JSON-encode the body). */
export async function uploadPdf(itemId: string, file: File): Promise<PaperFile> {
  await ensureCsrf()
  const token = document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1]
  const form = new FormData()
  form.append('file', file)
  const r = await fetch(`/api/v1/library/items/${itemId}/files`, {
    method: 'POST', body: form, credentials: 'same-origin', headers: token ? { 'X-CSRFToken': decodeURIComponent(token) } : {},
  })
  const data = await r.json().catch(() => null)
  if (!r.ok) {
    const body = (data as ApiErrorBody | null)?.error ?? { code: 'network_error', message: `Upload failed (${r.status})`, fields: {}, request_id: r.headers.get('X-Request-ID') ?? '' }
    throw new ApiError(r.status, body)
  }
  return data as PaperFile
}
