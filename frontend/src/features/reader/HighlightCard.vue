<script setup lang="ts">
import { ref, watch } from 'vue'
import { Trash2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import { HIGHLIGHT_COLORS, updateHighlight, deleteHighlight, type Highlight } from '@/lib/files'
import { toast } from '@/lib/toast'

const props = defineProps<{ h: Highlight; active: boolean }>()
const emit = defineEmits<{ go: []; changed: [Highlight]; deleted: [string] }>()
const comment = ref(props.h.comment)
watch(() => props.h.comment, (v) => (comment.value = v))
const swatch: Record<string, string> = { yellow: 'bg-yellow-300', green: 'bg-green-400', blue: 'bg-blue-400', pink: 'bg-pink-400' }
async function patch(body: { color?: Highlight['color']; comment?: string }) {
  try { emit('changed', await updateHighlight(props.h.id, body)) } catch (e) { toast(String(e), 'error') }
}
async function remove() {
  try { await deleteHighlight(props.h.id); emit('deleted', props.h.id) } catch (e) { toast(String(e), 'error') }
}
</script>
<template>
  <li class="rounded-md border p-3" :class="active ? 'border-primary bg-primary-soft/40' : 'border-border'" data-testid="highlight-card">
    <button class="w-full text-left" @click="emit('go')">
      <span class="text-xs text-muted">{{ $t('reader.pageShort', { n: h.page }) }}</span>
      <span class="mt-1 block border-l-4 pl-2 font-serif text-sm leading-snug" :class="{ 'border-yellow-300': h.color === 'yellow', 'border-green-400': h.color === 'green', 'border-blue-400': h.color === 'blue', 'border-pink-400': h.color === 'pink' }">{{ h.quote || $t('reader.noQuote') }}</span>
    </button>
    <div class="mt-2 flex items-center gap-1">
      <button v-for="c in HIGHLIGHT_COLORS" :key="c" class="size-5 rounded-full border-2" :class="[swatch[c], h.color === c ? 'border-fg' : 'border-transparent']" :aria-label="$t('reader.color', { c: $t(`reader.colors.${c}`) })" :aria-pressed="h.color === c" @click="patch({ color: c })" />
      <Button variant="ghost" size="icon-sm" class="ml-auto text-error" :aria-label="$t('reader.deleteHighlight')" @click="remove"><Trash2 /></Button>
    </div>
    <label class="sr-only" :for="`c-${h.id}`">{{ $t('reader.comment') }}</label>
    <textarea :id="`c-${h.id}`" v-model="comment" rows="2" maxlength="5000" :placeholder="$t('reader.commentPlaceholder')" class="mt-2 w-full rounded-md border border-border-strong bg-surface p-2 text-sm placeholder:text-muted" data-testid="highlight-comment" @blur="comment !== h.comment && patch({ comment })" />
  </li>
</template>
