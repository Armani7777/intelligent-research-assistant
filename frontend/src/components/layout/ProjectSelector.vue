<script setup lang="ts">
import { computed } from 'vue'
import { FolderKanban } from 'lucide-vue-next'
import { useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'
const ws = useWorkspaceStore()
const projects = useProjectsStore()
// A stored id that no longer belongs to an active project falls back to the global library.
const value = computed({
  get: () => (projects.active.some((p) => p.id === ws.projectId) ? ws.projectId! : ''),
  set: (v: string) => ws.setProject(v || null),
})
</script>
<template>
  <label class="block">
    <span class="mb-1 flex items-center gap-1.5 text-xs font-medium text-muted"><FolderKanban class="size-3.5" aria-hidden="true" />{{ $t('header.project') }}</span>
    <select v-model="value" class="h-9 w-full truncate rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="project-selector">
      <option value="">{{ $t('header.allProjects') }}</option>
      <option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option>
    </select>
  </label>
</template>
