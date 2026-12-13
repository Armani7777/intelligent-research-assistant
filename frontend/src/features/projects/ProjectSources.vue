<script setup lang="ts">
import { ref, watch } from 'vue'
import { BookOpen, Download, FolderMinus, Search } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { bulkAction, exportUrl, listItems, useLibraryStore, type LibraryItem } from '@/lib/library'
import { authorLine } from '@/lib/papers'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ projectId: string }>()
const { t } = useI18n()
const lib = useLibraryStore()
const items = ref<LibraryItem[] | null>(null)
const total = ref(0)
async function load() {
  items.value = null
  try {
    const r = await listItems({ project: props.projectId, per_page: 100, sort: 'added' })
    items.value = r.results
    total.value = r.total
  } catch (e) { items.value = []; toast(String(e), 'error') }
}
watch(() => [props.projectId, lib.version], load, { immediate: true })
async function unlink(it: LibraryItem) {
  await bulkAction([it.id], 'remove_from_project', props.projectId)
  toast(t('projects.sourceRemoved'))
  lib.changed()
}
const statusTone = { to_read: 'neutral', reading: 'primary', read: 'success' } as const
</script>
<template>
  <div class="flex flex-col gap-3">
    <div class="flex flex-wrap items-center gap-2">
      <p class="text-sm text-muted" data-testid="project-source-count">{{ $t('projects.sourceCount', { n: total }) }}</p>
      <div class="ml-auto flex gap-2">
        <Button as="RouterLink" to="/app/discover" variant="secondary" size="sm"><Search />{{ $t('projects.findPapers') }}</Button>
        <Button v-if="total" as="a" :href="exportUrl('bibtex', { project: projectId })" download variant="secondary" size="sm"><Download />BibTeX</Button>
      </div>
    </div>
    <div v-if="items === null" class="flex flex-col gap-2"><Skeleton v-for="i in 3" :key="i" class="h-14 w-full" /></div>
    <EmptyState v-else-if="!items.length" :icon="BookOpen" :title="$t('projects.noSources')" :body="$t('projects.noSourcesHint')" />
    <ul v-else class="divide-y divide-border rounded-lg border border-border bg-surface" data-testid="project-sources">
      <li v-for="it in items" :key="it.id" class="flex items-start gap-3 p-3">
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/app/papers/${it.paper.id}`" class="font-medium leading-snug hover:text-primary">{{ it.paper.title }}</RouterLink>
          <p class="mt-0.5 text-xs text-muted">{{ authorLine(it.paper) || $t('common.unknown') }} · {{ it.paper.year ?? $t('common.unknown') }}</p>
        </div>
        <Badge :tone="statusTone[it.status]">{{ $t(`library.status.${it.status}`) }}</Badge>
        <Button variant="ghost" size="icon-sm" :aria-label="`${$t('projects.removeSource')}: ${it.paper.title}`" @click="unlink(it)"><FolderMinus /></Button>
      </li>
    </ul>
  </div>
</template>
