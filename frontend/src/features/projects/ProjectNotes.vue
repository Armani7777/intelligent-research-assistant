<script setup lang="ts">
import { ref, watch } from 'vue'
import { Plus } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import NoteEditor from '@/features/notes/NoteEditor.vue'
import NoteCard from '@/features/notes/NoteCard.vue'
import { createNote, listNotes, useLibraryStore, type Note } from '@/lib/library'
import { toast } from '@/lib/toast'

const props = defineProps<{ projectId: string }>()
const lib = useLibraryStore()
const notes = ref<Note[] | null>(null)
const adding = ref(false)
const busy = ref(false)
async function load() {
  notes.value = null
  try { notes.value = await listNotes({ project: props.projectId }) } catch (e) { notes.value = []; toast(String(e), 'error') }
}
watch(() => props.projectId, load, { immediate: true })
async function add(v: { title: string; body: string }) {
  busy.value = true
  try {
    notes.value = [await createNote({ ...v, project_id: props.projectId }), ...(notes.value ?? [])]
    adding.value = false
    lib.changed()
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
</script>
<template>
  <div class="flex flex-col gap-3">
    <div class="flex justify-end"><Button v-if="!adding" size="sm" @click="adding = true"><Plus />{{ $t('notes.new') }}</Button></div>
    <section v-if="adding" class="rounded-lg border border-primary/40 bg-surface p-4"><NoteEditor :busy="busy" :submit-label="$t('notes.add')" @submit="add" @cancel="adding = false" /></section>
    <Skeleton v-if="notes === null" class="h-20 w-full" />
    <EmptyState v-else-if="!notes.length && !adding" :title="$t('notes.emptyProject')" />
    <NoteCard v-for="n in notes ?? []" :key="n.id" :note="n" show-links @changed="(x) => notes = notes!.map((o) => (o.id === x.id ? x : o))" @deleted="(id) => (notes = notes!.filter((o) => o.id !== id))" />
  </div>
</template>
