<script setup lang="ts">
import { ref, watch } from 'vue'
import { Plus } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import NoteEditor from './NoteEditor.vue'
import NoteCard from './NoteCard.vue'
import { createNote, listNotes, useLibraryStore, type Note } from '@/lib/library'
import { toast } from '@/lib/toast'

/** Notes attached to one library item (paper details, library side panel). */
const props = defineProps<{ itemId: string; projectId?: string | null }>()
const lib = useLibraryStore()
const notes = ref<Note[] | null>(null)
const adding = ref(false)
const busy = ref(false)
async function load() {
  notes.value = null
  try { notes.value = await listNotes({ library_item: props.itemId }) } catch (e) { notes.value = []; toast(String(e), 'error') }
}
watch(() => props.itemId, load, { immediate: true })
async function add(v: { title: string; body: string }) {
  busy.value = true
  try {
    const n = await createNote({ ...v, library_item_id: props.itemId, project_id: props.projectId ?? null })
    notes.value = [n, ...(notes.value ?? [])]
    adding.value = false
    lib.changed()
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
</script>
<template>
  <div class="flex flex-col gap-3">
    <div class="flex items-center justify-between">
      <h2 class="text-sm font-semibold">{{ $t('notes.title') }}<span v-if="notes" class="ml-1 font-normal text-muted">({{ notes.length }})</span></h2>
      <Button v-if="!adding" variant="secondary" size="sm" data-testid="add-note" @click="adding = true"><Plus />{{ $t('notes.add') }}</Button>
    </div>
    <NoteEditor v-if="adding" :busy="busy" :submit-label="$t('notes.add')" :show-title="false" @submit="add" @cancel="adding = false" />
    <Skeleton v-if="notes === null" class="h-16 w-full" />
    <p v-else-if="!notes.length && !adding" class="text-sm text-muted">{{ $t('notes.emptyItem') }}</p>
    <NoteCard v-for="n in notes ?? []" :key="n.id" :note="n" @changed="(x) => notes = notes!.map((o) => (o.id === x.id ? x : o))" @deleted="(id) => { notes = notes!.filter((o) => o.id !== id); lib.changed() }" />
  </div>
</template>
