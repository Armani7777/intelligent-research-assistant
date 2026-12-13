<script setup lang="ts">
import { ref } from 'vue'
import { Pencil, Trash2, FileText, FolderKanban } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import NoteEditor from './NoteEditor.vue'
import { deleteNote, updateNote, type Note } from '@/lib/library'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'
const props = withDefaults(defineProps<{ note: Note; showLinks?: boolean }>(), { showLinks: false })
const emit = defineEmits<{ changed: [Note]; deleted: [string] }>()
const { t, d } = useI18n()
const editing = ref(false)
const busy = ref(false)
const confirm = ref(false)
async function save(v: { title: string; body: string }) {
  busy.value = true
  try {
    emit('changed', await updateNote(props.note.id, v))
    editing.value = false
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
async function remove() {
  try {
    await deleteNote(props.note.id)
    emit('deleted', props.note.id)
    toast(t('notes.deleted'))
  } catch (e) { toast(String(e), 'error') }
}
</script>
<template>
  <article class="rounded-lg border border-border bg-surface p-4" data-testid="note-card">
    <NoteEditor v-if="editing" :initial-title="note.title" :initial-body="note.body" :busy="busy" :submit-label="$t('common.save')" @submit="save" @cancel="editing = false" />
    <template v-else>
      <div class="flex items-start gap-2">
        <h3 class="min-w-0 flex-1 font-medium leading-snug" :class="!note.title && 'text-muted'">{{ note.title || $t('notes.untitled') }}</h3>
        <Button variant="ghost" size="icon-sm" :aria-label="`${$t('projects.edit')}: ${note.title || $t('notes.untitled')}`" @click="editing = true"><Pencil /></Button>
        <Button variant="ghost" size="icon-sm" class="text-error" :aria-label="`${$t('notes.delete')}: ${note.title || $t('notes.untitled')}`" @click="confirm = true"><Trash2 /></Button>
      </div>
      <!-- Rendered as plain text: note bodies are never interpreted as HTML. -->
      <p class="mt-2 whitespace-pre-wrap break-words font-serif text-[15px] leading-relaxed">{{ note.body }}</p>
      <div class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        <span>{{ $t('notes.updated') }} {{ d(new Date(note.updated_at), 'short') }}</span>
        <RouterLink v-if="showLinks && note.paper" :to="`/app/papers/${note.paper.paper_id}`" class="flex min-w-0 items-center gap-1 hover:text-primary"><FileText class="size-3.5 shrink-0" /><span class="truncate">{{ note.paper.title }}</span></RouterLink>
        <RouterLink v-if="showLinks && note.project_id" :to="`/app/projects/${note.project_id}`" class="flex items-center gap-1 hover:text-primary"><FolderKanban class="size-3.5" />{{ note.project_title }}</RouterLink>
      </div>
    </template>
    <ConfirmDialog v-model:open="confirm" :title="$t('notes.deleteTitle')" :body="$t('notes.deleteBody')" :confirm-label="$t('notes.delete')" @confirm="remove" />
  </article>
</template>
