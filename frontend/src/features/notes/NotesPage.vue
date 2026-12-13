<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NotebookPen, Plus } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import NoteEditor from './NoteEditor.vue'
import NoteCard from './NoteCard.vue'
import { createNote, listNotes, useLibraryStore, type Note } from '@/lib/library'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'

defineOptions({ name: 'NotesPage' })
const route = useRoute()
const router = useRouter()
const projects = useProjectsStore()
const lib = useLibraryStore()
const project = computed(() => (typeof route.query.project === 'string' ? route.query.project : ''))
const notes = ref<Note[] | null>(null)
const error = ref('')
const adding = ref(false)
const busy = ref(false)
async function load() {
  notes.value = null
  error.value = ''
  try { notes.value = await listNotes(project.value ? { project: project.value } : {}) } catch (e) { error.value = String(e) }
}
watch(project, load, { immediate: true })
async function add(v: { title: string; body: string }) {
  busy.value = true
  try {
    const n = await createNote({ ...v, project_id: project.value || null })
    notes.value = [n, ...(notes.value ?? [])]
    adding.value = false
    lib.changed()
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
</script>
<template>
  <div class="mx-auto flex max-w-4xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('notes.title')" :subtitle="$t('notes.subtitle')" :prototype="false">
      <template #actions>
        <label class="flex items-center gap-2 text-sm text-muted">{{ $t('common.project') }}
          <select :value="project" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm text-fg" data-testid="notes-project-filter" @change="router.replace({ query: { project: ($event.target as HTMLSelectElement).value || undefined } })">
            <option value="">{{ $t('common.all') }}</option>
            <option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option>
          </select>
        </label>
        <Button v-if="!adding" size="sm" @click="adding = true"><Plus />{{ $t('notes.new') }}</Button>
      </template>
    </PageHeader>
    <section v-if="adding" class="rounded-lg border border-primary/40 bg-surface p-4"><NoteEditor :busy="busy" :submit-label="$t('notes.add')" @submit="add" @cancel="adding = false" /></section>
    <ErrorState v-if="error" :title="$t('states.errorTitle')" :body="error" @retry="load" />
    <div v-else-if="notes === null" class="flex flex-col gap-2" aria-busy="true"><Skeleton v-for="i in 3" :key="i" class="h-24 w-full" /></div>
    <EmptyState v-else-if="!notes.length && !adding" :icon="NotebookPen" :title="$t('notes.empty')" :body="$t('notes.emptyHint')"><Button size="sm" @click="adding = true"><Plus />{{ $t('notes.new') }}</Button></EmptyState>
    <div v-else class="flex flex-col gap-2" data-testid="notes-list">
      <NoteCard v-for="n in notes" :key="n.id" :note="n" show-links @changed="(x) => notes = notes!.map((o) => (o.id === x.id ? x : o))" @deleted="(id) => { notes = notes!.filter((o) => o.id !== id); lib.changed() }" />
    </div>
  </div>
</template>
