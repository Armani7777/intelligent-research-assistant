import { defineStore } from 'pinia'
import { ref } from 'vue'

/** UI state shared by the shell: project context and sidebar. */
export const useWorkspaceStore = defineStore('workspace', () => {
  const projectId = ref<string | null>(localStorage.getItem('ira.project'))
  const sidebarCollapsed = ref(localStorage.getItem('ira.sidebar') === 'collapsed')
  const showFuture = ref(new URLSearchParams(location.search).has('future') || localStorage.getItem('ira.future') === '1')
  function setProject(id: string | null) {
    projectId.value = id
    if (id) localStorage.setItem('ira.project', id)
    else localStorage.removeItem('ira.project')
  }
  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
    localStorage.setItem('ira.sidebar', sidebarCollapsed.value ? 'collapsed' : 'open')
  }
  return { projectId, sidebarCollapsed, showFuture, setProject, toggleSidebar }
})
