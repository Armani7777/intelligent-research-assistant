<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { Pencil, Archive, ArchiveRestore, FolderSearch } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ProjectForm from './ProjectForm.vue'
import ProjectSources from './ProjectSources.vue'
import DocumentList from '@/features/documents/DocumentList.vue'
import ReviewList from '@/features/reviews/ReviewList.vue'
import ProjectNotes from './ProjectNotes.vue'
import Recommendations from '@/features/recommendations/Recommendations.vue'
import { ApiError, type Project } from '@/lib/api/client'
import { archiveProject, getProject, restoreProject, useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'
import { useI18n } from 'vue-i18n'

const { d } = useI18n()
const route = useRoute()
const router = useRouter()
const tab = computed(() => (typeof route.query.tab === 'string' ? route.query.tab : 'overview'))
function setTab(v: string) { router.replace({ query: { ...route.query, tab: v === 'overview' ? undefined : v } }) }
const store = useProjectsStore()
const project = ref<Project | null>(null)
const state = ref<'loading' | 'ok' | 'notfound' | 'error'>('loading')
const err = ref({ message: '', rid: '' })
const editOpen = ref(false)
const confirmOpen = ref(false)

async function load() {
  state.value = 'loading'
  try {
    project.value = await getProject(String(route.params.id))
    state.value = 'ok'
    // Opening an active project makes it the working context (saves from search go into it).
    if (project.value.status === 'active') useWorkspaceStore().setProject(project.value.id)
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) state.value = 'notfound'
    else { err.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }; state.value = 'error' }
  }
}
watch(() => route.params.id, load, { immediate: true })
async function archive() { project.value = await archiveProject(project.value!.id); await store.refresh() }
async function restore() { project.value = await restoreProject(project.value!.id); await store.refresh() }
async function onSaved(p: Project) { project.value = p; await store.refresh() }
const tabCls = '-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary'
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <div v-if="state === 'loading'" aria-busy="true"><Skeleton class="h-6 w-1/2" /><Skeleton class="mt-3 h-4 w-3/4" /></div>
    <EmptyState v-else-if="state === 'notfound'" :icon="FolderSearch" :title="$t('projects.notFound')" :body="$t('projects.notFoundBody')"><Button as="RouterLink" to="/app/projects" variant="secondary">{{ $t('projects.title') }}</Button></EmptyState>
    <ErrorState v-else-if="state === 'error'" :title="$t('states.errorTitle')" :body="err.message" :request-id="err.rid" @retry="load" />
    <template v-else-if="project">
      <PageHeader :title="project.title" :subtitle="project.question || undefined" :prototype="false">
        <template #actions>
          <Badge :tone="project.status === 'active' ? 'success' : 'neutral'">{{ $t(`projects.${project.status}`) }}</Badge>
          <Button variant="secondary" size="sm" @click="editOpen = true"><Pencil />{{ $t('projects.edit') }}</Button>
          <Button v-if="project.status === 'active'" variant="secondary" size="sm" @click="confirmOpen = true"><Archive />{{ $t('projects.archive') }}</Button>
          <Button v-else variant="secondary" size="sm" @click="restore"><ArchiveRestore />{{ $t('projects.restore') }}</Button>
        </template>
      </PageHeader>
      <TabsRoot :model-value="tab" @update:model-value="(v) => setTab(String(v))">
        <TabsList class="flex gap-4 border-b border-border">
          <TabsTrigger v-for="tb in ['overview', 'sources', 'related', 'notes', 'reviews', 'documents']" :key="tb" :value="tb" :class="tabCls">{{ $t(`projects.tabs.${tb}`) }}</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" class="pt-4">
          <dl class="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[10rem_1fr]">
            <dt class="text-muted">{{ $t('projects.question') }}</dt><dd :class="!project.question && 'italic text-muted'">{{ project.question || $t('projects.noQuestion') }}</dd>
            <dt class="text-muted">{{ $t('projects.description') }}</dt><dd class="whitespace-pre-line" :class="!project.description && 'italic text-muted'">{{ project.description || '—' }}</dd>
            <dt class="text-muted">{{ $t('projects.created') }}</dt><dd>{{ d(new Date(project.created_at), 'long') }}</dd>
            <dt class="text-muted">{{ $t('common.updated') }}</dt><dd>{{ d(new Date(project.updated_at), 'long') }}</dd>
          </dl>
        </TabsContent>
        <TabsContent value="sources" class="pt-4"><ProjectSources :project-id="project.id" /></TabsContent>
        <TabsContent value="related" class="pt-4"><Recommendations :project-id="project.id" /></TabsContent>
        <TabsContent value="notes" class="pt-4"><ProjectNotes :project-id="project.id" /></TabsContent>
        <TabsContent value="reviews" class="pt-4"><ReviewList :project-id="project.id" :archived="project.status === 'archived'" /></TabsContent>
        <TabsContent value="documents" class="pt-4"><DocumentList :project-id="project.id" :archived="project.status === 'archived'" /></TabsContent>
      </TabsRoot>
      <ProjectForm v-model:open="editOpen" :project="project" @saved="onSaved" />
      <ConfirmDialog v-model:open="confirmOpen" :title="$t('projects.archiveTitle')" :body="$t('projects.archiveBody')" :confirm-label="$t('projects.archive')" @confirm="archive" />
    </template>
  </div>
</template>
