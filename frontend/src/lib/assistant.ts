import { api, unwrap } from '@/lib/api/client'
import type { components } from '@/lib/api/schema'

export type AssistantStatus = components['schemas']['AssistantStatus']
export type Conversation = components['schemas']['Conversation']
export type AssistantMessage = components['schemas']['AssistantMessage']
export type AssistantSource = components['schemas']['AssistantSource']

export async function getStatus() {
  return unwrap(await api.GET('/api/v1/assistant/status'))
}
export async function setConsent(accept: boolean) {
  if (accept) return unwrap(await api.POST('/api/v1/assistant/consent', { body: { accept: true } }))
  return unwrap(await api.DELETE('/api/v1/assistant/consent'))
}
export async function listConversations(project?: string) {
  return unwrap(await api.GET('/api/v1/assistant/conversations', { params: { query: project ? { project } : {} } }))
}
export async function createConversation(body: { title?: string; project_id?: string | null }) {
  return unwrap(await api.POST('/api/v1/assistant/conversations', { body }))
}
export async function removeConversation(id: string) {
  await api.DELETE('/api/v1/assistant/conversations/{id}', { params: { path: { id } } })
}
export async function listMessages(id: string) {
  return unwrap(await api.GET('/api/v1/assistant/conversations/{id}/messages', { params: { path: { id } } }))
}
export async function ask(id: string, question: string, item_ids: string[] = []) {
  return unwrap(await api.POST('/api/v1/assistant/conversations/{id}/messages', { params: { path: { id } }, body: { question, item_ids } }))
}

/** "$0.0213" for small amounts, "$1.25" otherwise. */
export function usd(n: number | string): string {
  const v = Number(n)
  return v > 0 && v < 1 ? `$${v.toFixed(4)}` : `$${v.toFixed(2)}`
}
