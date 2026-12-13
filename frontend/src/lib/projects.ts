import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, unwrap, type Project } from '@/lib/api/client'

/** Active projects cache for the shell (selector, overview). Pages fetch their own lists. */
export const useProjectsStore = defineStore('projects', () => {
  const active = ref<Project[]>([])
  const loaded = ref(false)
  async function refresh() {
    active.value = unwrap(await api.GET('/api/v1/projects', { params: { query: { status: 'active', page_size: 100 } } })).results
    loaded.value = true
  }
  return { active, loaded, refresh }
})

export async function listProjects(status: 'active' | 'archived', cursor?: string) {
  return unwrap(await api.GET('/api/v1/projects', { params: { query: { status, cursor } } }))
}
export async function createProject(body: { title: string; question?: string; description?: string }) {
  return unwrap(await api.POST('/api/v1/projects', { body: { question: '', description: '', ...body } }))
}
export async function getProject(id: string) {
  return unwrap(await api.GET('/api/v1/projects/{id}', { params: { path: { id } } }))
}
export async function updateProject(id: string, body: { title?: string; question?: string; description?: string }) {
  return unwrap(await api.PATCH('/api/v1/projects/{id}', { params: { path: { id } }, body }))
}
export async function archiveProject(id: string) {
  return unwrap(await api.POST('/api/v1/projects/{id}/archive', { params: { path: { id } } }))
}
export async function restoreProject(id: string) {
  return unwrap(await api.POST('/api/v1/projects/{id}/restore', { params: { path: { id } } }))
}
