<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { BookOpen, Search } from 'lucide-vue-next'
import Drawer from '@/components/ui/Drawer.vue'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import { searchFile, type FileSearchHit } from '@/lib/files'
import { putCell, type Cell, type Column, type Entry } from '@/lib/reviews'
import { markTerms } from '@/lib/algorithms'
import { toast } from '@/lib/toast'
import { ApiError } from '@/lib/api/client'

const open = defineModel<boolean>('open', { default: false })
const props = defineProps<{ entry: Entry | null; column: Column | null }>()
const emit = defineEmits<{ saved: [cell: Cell | null] }>()

const files = computed(() => (props.entry?.item.files ?? []) as { id: string; filename: string; page_count: number | null }[])
const fileId = ref('')
const q = ref('')
const hits = ref<FileSearchHit[] | null>(null)
const busy = ref(false)
const cell = computed(() => (props.entry && props.column ? (props.entry.cells[props.column.id] as Cell | undefined) : undefined))

watch(open, (o) => {
  if (!o) return
  fileId.value = files.value[0]?.id ?? ''
  q.value = cell.value?.value ?? ''
  hits.value = null
  if (q.value && fileId.value) void search()
})
async function search() {
  if (!fileId.value || q.value.trim().length < 2) return
  try { hits.value = (await searchFile(fileId.value, q.value.trim())).results } catch (e) { hits.value = []; toast(String(e), 'error') }
}
async function use(h: FileSearchHit | null) {
  if (!props.entry || !props.column) return
  busy.value = true
  try {
    const quote = h ? h.snippet.replace(/^…|…$/g, '').trim().slice(0, 1000) : ''
    const c = await putCell(props.entry.id, props.column.id, cell.value?.value ?? '', h ? { file_id: fileId.value, page: h.page, quote } : null)
    emit('saved', c)
    open.value = false
  } catch (e) { toast(e instanceof ApiError ? Object.values(e.body.fields).flat()[0] ?? e.body.message : String(e), 'error') } finally { busy.value = false }
}
</script>
<template>
  <Drawer v-model:open="open" :title="$t('reviews.evidenceTitle', { column: column?.name ?? '' })" :description="entry?.item.title">
    <div v-if="!files.length" class="text-sm text-muted">{{ $t('reviews.noPdf') }}</div>
    <template v-else>
      <div v-if="cell?.evidence" class="mb-4 rounded-md border border-border p-3 text-sm">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">{{ $t('reviews.currentEvidence') }}</p>
        <blockquote class="mt-1 font-serif">“{{ cell.evidence.quote }}”</blockquote>
        <div class="mt-2 flex gap-2">
          <Button v-if="cell.evidence.file_id" as="RouterLink" :to="`/app/read/${cell.evidence.file_id}?page=${cell.evidence.page}`" size="sm" variant="secondary"><BookOpen />{{ $t('assistant.openAtPage', { n: cell.evidence.page }) }}</Button>
          <Button size="sm" variant="ghost" :disabled="busy" @click="use(null)">{{ $t('reviews.removeEvidence') }}</Button>
        </div>
      </div>
      <form class="flex flex-wrap gap-2" @submit.prevent="search">
        <Select v-if="files.length > 1" v-model="fileId" :options="files.map((f) => ({ value: f.id, label: f.filename }))" :aria-label="$t('reviews.pdf')" />
        <label class="relative min-w-0 flex-1"><span class="sr-only">{{ $t('reviews.searchPdf') }}</span>
          <Search class="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
          <Input v-model="q" type="search" class="pl-8" :placeholder="$t('reviews.searchPdf')" />
        </label>
        <Button type="submit" variant="secondary">{{ $t('discover.submit') }}</Button>
      </form>
      <p v-if="hits && !hits.length" class="mt-3 text-sm text-muted">{{ $t('reviews.noHits') }}</p>
      <ul v-else-if="hits" class="mt-3 flex flex-col gap-2" :aria-label="$t('reviews.passages')">
        <li v-for="h in hits" :key="h.chunk_id" class="rounded-md border border-border p-3 text-sm">
          <p class="text-xs font-medium text-muted">{{ $t('reviews.pageN', { n: h.page }) }}</p>
          <p class="mt-1 font-serif leading-relaxed"><template v-for="(seg, i) in markTerms(h.snippet, q)" :key="i"><mark v-if="seg.hit" class="rounded-sm bg-warning-soft text-inherit">{{ seg.t }}</mark><template v-else>{{ seg.t }}</template></template></p>
          <Button size="sm" class="mt-2" :disabled="busy" @click="use(h)">{{ $t('reviews.useEvidence') }}</Button>
        </li>
      </ul>
    </template>
  </Drawer>
</template>
