<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { FolderPlus, Archive, ArchiveRestore, FolderKanban } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ProjectForm from './ProjectForm.vue'
import { ApiError, type Project } from '@/lib/api/client'
import { archiveProject, listProjects, restoreProject, useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

const { t, d } = useI18n()
const route = useRoute()
const router = useRouter()
const store = useProjectsStore()
const tab = computed(() => (route.query.tab === 'archived' ? 'archived' : 'active'))
const items = ref<Project[]>([])
const next = ref<string | null>(null)
const state = ref<'loading' | 'ok' | 'error'>('loading')
const errorInfo = ref<{ message: string; rid: string }>({ message: '', rid: '' })
const formOpen = ref(false)
const archiving = ref<Project | null>(null)
const confirmOpen = computed({ get: () => archiving.value !== null, set: (v) => { if (!v) archiving.value = null } })

function cursorOf(url: string | null | undefined) { return url ? new URL(url, location.origin).searchParams.get('cursor') : null }
async function load(more = false) {
  if (!more) state.value = 'loading'
  try {
    const page = await listProjects(tab.value, more ? next.value ?? undefined : undefined)
    items.value = more ? [...items.value, ...page.results] : page.results
    next.value = cursorOf(page.next)
    state.value = 'ok'
  } catch (e) {
    errorInfo.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }
    state.value = 'error'
  }
}
watch(tab, () => load(), { immediate: true })

async function confirmArchive() {
  const p = archiving.value!
  await archiveProject(p.id)
  toast(t('projects.archivedToast', { title: p.title }), 'success')
  await Promise.all([load(), store.refresh()])
}
async function restore(p: Project) {
  await restoreProject(p.id)
  toast(t('projects.restoredToast', { title: p.title }), 'success')
  await Promise.all([load(), store.refresh()])
}
async function onSaved(p: Project) {
  await store.refresh()
  router.push(`/app/projects/${p.id}`)
}
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('projects.title')" :prototype="false"><template #actions><Button size="sm" data-testid="new-project" @click="formOpen = true"><FolderPlus />{{ $t('projects.new') }}</Button></template></PageHeader>
    <div role="tablist" class="flex gap-4 border-b border-border">
      <button v-for="tb in ['active', 'archived']" :key="tb" role="tab" :aria-selected="tab === tb" class="-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted aria-selected:border-primary aria-selected:text-primary" @click="router.replace({ query: { tab: tb === 'active' ? undefined : tb } })">{{ $t(`projects.${tb}`) }}</button>
    </div>
    <div v-if="state === 'loading'" class="grid gap-3 md:grid-cols-2" aria-busy="true"><div v-for="i in 4" :key="i" class="rounded-lg border border-border bg-surface p-4"><Skeleton class="h-4 w-1/2" /><Skeleton class="mt-3 h-3 w-full" /><Skeleton class="mt-2 h-3 w-2/3" /></div></div>
    <ErrorState v-else-if="state === 'error'" :title="$t('states.errorTitle')" :body="errorInfo.message" :request-id="errorInfo.rid" @retry="load()" />
    <EmptyState v-else-if="!items.length" :icon="FolderKanban" :title="tab === 'active' ? $t('projects.emptyActive') : $t('projects.emptyArchived')" :body="tab === 'active' ? $t('overview.emptyBody') : undefined">
      <Button v-if="tab === 'active'" @click="formOpen = true"><FolderPlus />{{ $t('projects.new') }}</Button>
    </EmptyState>
    <template v-else>
      <ul class="grid gap-3 md:grid-cols-2" data-testid="project-list">
        <li v-for="p in items" :key="p.id" class="flex flex-col rounded-lg border border-border bg-surface p-4">
          <div class="flex items-start gap-2">
            <RouterLink :to="`/app/projects/${p.id}`" class="flex-1 font-semibold hover:text-primary">{{ p.title }}</RouterLink>
            <Badge :tone="p.status === 'active' ? 'success' : 'neutral'">{{ $t(`projects.${p.status}`) }}</Badge>
          </div>
          <p v-if="p.question" class="mt-2 line-clamp-3 text-sm text-muted">{{ p.question }}</p>
          <p v-else class="mt-2 text-sm italic text-muted">{{ $t('projects.noQuestion') }}</p>
          <div class="mt-auto flex items-center pt-4 text-xs text-muted">
            <span>{{ $t('common.updated') }} {{ d(new Date(p.updated_at), 'short') }}</span>
            <Button v-if="p.status === 'active'" variant="ghost" size="sm" class="ml-auto" @click="archiving = p"><Archive />{{ $t('projects.archive') }}</Button>
            <Button v-else variant="ghost" size="sm" class="ml-auto" @click="restore(p)"><ArchiveRestore />{{ $t('projects.restore') }}</Button>
          </div>
        </li>
      </ul>
      <Button v-if="next" variant="secondary" class="self-center" @click="load(true)">{{ $t('common.loadMore') }}</Button>
    </template>
    <ProjectForm v-model:open="formOpen" @saved="onSaved" />
    <ConfirmDialog v-model:open="confirmOpen" :title="$t('projects.archiveTitle')" :body="$t('projects.archiveBody')" :confirm-label="$t('projects.archive')" @confirm="confirmArchive" />
  </div>
</template>
