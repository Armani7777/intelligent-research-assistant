<script setup lang="ts">
import { ref } from 'vue'
import Button from '@/components/ui/Button.vue'
const props = withDefaults(defineProps<{ initialTitle?: string; initialBody?: string; busy?: boolean; submitLabel: string; showTitle?: boolean }>(), { initialTitle: '', initialBody: '', busy: false, showTitle: true })
const emit = defineEmits<{ submit: [{ title: string; body: string }]; cancel: [] }>()
const title = ref(props.initialTitle)
const body = ref(props.initialBody)
const MAX = 20000
function submit() {
  if (!body.value.trim()) return
  emit('submit', { title: title.value.trim(), body: body.value })
}
</script>
<template>
  <form class="flex flex-col gap-2" @submit.prevent="submit">
    <label v-if="showTitle" class="sr-only" for="note-title">{{ $t('notes.noteTitle') }}</label>
    <input v-if="showTitle" id="note-title" v-model="title" maxlength="200" :placeholder="$t('notes.noteTitle')" class="h-9 rounded-md border border-border-strong bg-surface px-3 text-sm placeholder:text-muted" />
    <label class="sr-only" for="note-body">{{ $t('notes.body') }}</label>
    <textarea id="note-body" v-model="body" rows="4" :maxlength="MAX" required :placeholder="$t('notes.bodyPlaceholder')" class="min-h-24 rounded-md border border-border-strong bg-surface p-3 font-serif text-[15px] leading-relaxed placeholder:font-sans placeholder:text-sm placeholder:text-muted" data-testid="note-body" />
    <div class="flex items-center gap-2">
      <span class="text-xs tabular-nums text-muted" :class="body.length > MAX * 0.9 && 'text-warning'">{{ body.length.toLocaleString('en') }} / {{ MAX.toLocaleString('en') }}</span>
      <Button variant="ghost" size="sm" class="ml-auto" @click="emit('cancel')">{{ $t('common.cancel') }}</Button>
      <Button type="submit" size="sm" :disabled="busy || !body.trim()" data-testid="note-save">{{ submitLabel }}</Button>
    </div>
  </form>
</template>
