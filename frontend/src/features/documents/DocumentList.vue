<script setup lang="ts">
import { ref, watch } from 'vue'
import { FilePlus2, FileText, Trash2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { createDocument, deleteDocument, listDocuments, type DocSummary } from '@/lib/documents'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'

/** Documents of one project (projectId set) or of the whole workspace. */
const props = defineProps<{ projectId?: string; archived?: boolean }>()
const { t, d } = useI18n()
const router = useRouter()
const projects = useProjectsStore()
const docs = ref<DocSummary[] | null>(null)
const adding = ref(false)
const newTitle = ref('')
const newProject = ref('')
const busy = ref(false)
const toDelete = ref<DocSummary | null>(null)

async function load() {
  docs.value = null
  try { docs.value = await listDocuments(props.projectId) } catch (e) { docs.value = []; toast(String(e), 'error') }
}
watch(() => props.projectId, load, { immediate: true })
watch(adding, (a) => {
  if (!a) return
  newTitle.value = ''
  newProject.value = props.projectId ?? projects.active[0]?.id ?? ''
  if (!props.projectId) void projects.refresh()
})
async function create() {
  const pid = props.projectId ?? newProject.value
  if (!newTitle.value.trim() || !pid) return
  busy.value = true
  try {
    const doc = await createDocument(pid, newTitle.value.trim())
    await router.push(`/app/documents/${doc.id}`)
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
async function remove() {
  const doc = toDelete.value
  if (!doc) return
  try {
    await deleteDocument(doc.id)
    docs.value = (docs.value ?? []).filter((x) => x.id !== doc.id)
    toast(t('documents.deleted', { title: doc.title }))
  } catch (e) { toast(String(e), 'error') }
}
</script>
<template>
  <div class="flex flex-col gap-3">
    <div class="flex justify-end"><Button v-if="!adding && !archived" size="sm" @click="adding = true"><FilePlus2 />{{ $t('documents.new') }}</Button></div>
    <form v-if="adding" class="flex flex-wrap items-end gap-2 rounded-lg border border-primary/40 bg-surface p-4" @submit.prevent="create">
      <label class="flex min-w-56 flex-1 flex-col gap-1 text-sm font-medium">{{ $t('documents.docTitle') }}<Input v-model="newTitle" maxlength="300" required autofocus /></label>
      <label v-if="!projectId" class="flex flex-col gap-1 text-sm font-medium">{{ $t('common.project') }}
        <Select v-model="newProject" :options="projects.active.map((p) => ({ value: p.id, label: p.title }))" class="min-w-48" />
      </label>
      <Button type="submit" :disabled="busy || !newTitle.trim() || !(projectId ?? newProject)">{{ $t('documents.create') }}</Button>
      <Button variant="ghost" @click="adding = false">{{ $t('common.cancel') }}</Button>
      <p v-if="!projectId && !projects.active.length" class="w-full text-sm text-muted">{{ $t('documents.needProject') }}</p>
    </form>
    <Skeleton v-if="docs === null" class="h-16 w-full" />
    <EmptyState v-else-if="!docs.length && !adding" :icon="FileText" :title="$t('documents.empty')" :body="$t('documents.emptyBody')" />
    <ul v-else class="flex flex-col divide-y divide-border rounded-lg border border-border bg-surface">
      <li v-for="doc in docs" :key="doc.id" class="flex items-center gap-3 p-3">
        <FileText class="size-5 shrink-0 text-muted" aria-hidden="true" />
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/app/documents/${doc.id}`" class="block truncate font-medium hover:text-primary">{{ doc.title }}</RouterLink>
          <p class="truncate text-xs text-muted">
            <template v-if="!projectId">{{ doc.project.title }} · </template>{{ $t('documents.words', { n: doc.word_count }) }} · {{ $t('documents.citations', { n: doc.citation_count }) }} · {{ doc.citation_style.toUpperCase() }} · {{ $t('common.updated') }} {{ d(new Date(doc.updated_at), 'short') }}
          </p>
        </div>
        <Button variant="ghost" size="icon-sm" :aria-label="$t('documents.deleteNamed', { title: doc.title })" @click="toDelete = doc"><Trash2 /></Button>
      </li>
    </ul>
    <ConfirmDialog :open="!!toDelete" :title="$t('documents.deleteTitle')" :body="$t('documents.deleteBody', { title: toDelete?.title ?? '' })" :confirm-label="$t('documents.delete')" @update:open="(o: boolean) => { if (!o) toDelete = null }" @confirm="remove" />
  </div>
</template>
