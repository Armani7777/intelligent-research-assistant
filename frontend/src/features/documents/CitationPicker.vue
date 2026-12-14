<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle, DialogDescription } from 'reka-ui'
import { Search, X } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import { listItems, type LibraryItem } from '@/lib/library'
import type { CitationAttrs } from '@/lib/documents'
import { useI18n } from 'vue-i18n'

const open = defineModel<boolean>('open', { default: false })
const props = defineProps<{ projectId: string; initial?: CitationAttrs['items'] | null; editing?: boolean }>()
const emit = defineEmits<{ insert: [items: CitationAttrs['items']]; remove: [] }>()
const { t } = useI18n()

const q = ref('')
const scope = ref<'project' | 'library'>('project')
const results = ref<LibraryItem[] | null>(null)
const error = ref('')
const picked = ref<{ item: Pick<LibraryItem, 'id'> & { paper?: LibraryItem['paper'] }; locator: string }[]>([])
const known = new Map<string, LibraryItem>()
let seq = 0

async function search() {
  const mine = ++seq
  error.value = ''
  try {
    const r = await listItems({ q: q.value.trim() || undefined, per_page: 20, project: scope.value === 'project' ? props.projectId : undefined })
    if (mine !== seq) return
    r.results.forEach((i) => known.set(i.id, i))
    results.value = r.results
  } catch (e) { if (mine === seq) { results.value = []; error.value = String(e) } }
}
let timer: ReturnType<typeof setTimeout> | undefined
watch(q, () => { clearTimeout(timer); timer = setTimeout(search, 250) })
watch(scope, search)
watch(open, (o) => {
  if (!o) return
  q.value = ''
  picked.value = (props.initial ?? []).map((x) => ({ item: known.get(x.item_id) ?? { id: x.item_id }, locator: x.locator }))
  scope.value = 'project'
  void search().then(() => { if (results.value && !results.value.length && !props.initial?.length) scope.value = 'library' })
})
const pickedIds = computed(() => new Set(picked.value.map((p) => p.item.id)))
function toggle(i: LibraryItem) {
  if (pickedIds.value.has(i.id)) picked.value = picked.value.filter((p) => p.item.id !== i.id)
  else if (picked.value.length < 20) picked.value = [...picked.value, { item: i, locator: '' }]
}
function title(p: { item: { id: string; paper?: LibraryItem['paper'] } }) { return p.item.paper?.title ?? known.get(p.item.id)?.paper.title ?? t('documents.unknownSource') }
function byline(i: LibraryItem) { return [i.paper.authors[0] ? i.paper.authors[0] + (i.paper.authors_total > 1 ? ' et al.' : '') : '', i.paper.year].filter(Boolean).join(' · ') }
function submit() {
  if (!picked.value.length) return
  emit('insert', picked.value.map((p) => ({ item_id: p.item.id, locator: p.locator.trim() })))
  open.value = false
}
</script>
<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-[var(--overlay)]" />
      <DialogContent class="fixed left-1/2 top-1/2 z-50 flex max-h-[min(90vh,44rem)] w-[min(94vw,40rem)] -translate-x-1/2 -translate-y-1/2 flex-col rounded-lg border border-border bg-surface shadow-card" @open-auto-focus.prevent="($event.target as HTMLElement)?.querySelector<HTMLInputElement>('input[type=search]')?.focus()">
        <div class="border-b border-border p-4">
          <DialogTitle class="text-base font-semibold">{{ editing ? $t('documents.editCitation') : $t('documents.insertCitation') }}</DialogTitle>
          <DialogDescription class="mt-1 text-sm text-muted">{{ $t('documents.pickerHint') }}</DialogDescription>
          <div class="mt-3 flex flex-wrap items-center gap-2">
            <label class="relative min-w-0 flex-1">
              <span class="sr-only">{{ $t('documents.searchLibrary') }}</span>
              <Search class="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
              <Input v-model="q" type="search" class="pl-8" :placeholder="$t('documents.searchLibrary')" />
            </label>
            <div class="flex rounded-md border border-border-strong p-0.5 text-sm" role="radiogroup" :aria-label="$t('documents.scope')">
              <button v-for="s in (['project', 'library'] as const)" :key="s" type="button" role="radio" :aria-checked="scope === s" class="rounded px-2.5 py-1" :class="scope === s ? 'bg-primary-soft font-medium text-primary' : 'text-muted'" @click="scope = s">{{ $t(`documents.scope_${s}`) }}</button>
            </div>
          </div>
        </div>
        <div class="min-h-0 flex-1 overflow-y-auto p-2">
          <p v-if="error" class="p-3 text-sm text-error" role="alert">{{ error }}</p>
          <p v-else-if="results && !results.length" class="p-3 text-sm text-muted">{{ scope === 'project' ? $t('documents.noProjectSources') : $t('documents.noLibraryMatch') }}</p>
          <ul v-else :aria-label="$t('documents.results')" class="flex flex-col">
            <li v-for="i in results ?? []" :key="i.id">
              <label class="flex cursor-pointer items-start gap-3 rounded-md p-2 hover:bg-surface-muted">
                <input type="checkbox" class="mt-1 size-4 accent-[var(--primary)]" :checked="pickedIds.has(i.id)" @change="toggle(i)" />
                <span class="min-w-0"><span class="line-clamp-2 text-sm font-medium">{{ i.paper.title }}</span><span class="text-xs text-muted">{{ byline(i) }}</span></span>
              </label>
            </li>
          </ul>
        </div>
        <div v-if="picked.length" class="border-t border-border p-3">
          <p class="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('documents.inThisCitation', { n: picked.length }) }}</p>
          <ul class="flex max-h-40 flex-col gap-1.5 overflow-y-auto">
            <li v-for="(p, idx) in picked" :key="p.item.id" class="flex items-center gap-2">
              <span class="min-w-0 flex-1 truncate text-sm">{{ title(p) }}</span>
              <label class="flex items-center gap-1 text-xs text-muted">{{ $t('documents.page') }}<Input v-model="picked[idx]!.locator" class="h-8 w-20" maxlength="40" :aria-label="$t('documents.pageFor', { title: title(p) })" /></label>
              <Button variant="ghost" size="icon-sm" :aria-label="$t('documents.removeSource', { title: title(p) })" @click="picked = picked.filter((x) => x.item.id !== p.item.id)"><X /></Button>
            </li>
          </ul>
        </div>
        <div class="flex items-center gap-2 border-t border-border p-4">
          <Button v-if="editing" variant="ghost" class="text-error" @click="emit('remove'); open = false">{{ $t('documents.removeCitation') }}</Button>
          <span class="flex-1" />
          <Button variant="secondary" @click="open = false">{{ $t('common.cancel') }}</Button>
          <Button :disabled="!picked.length" @click="submit">{{ editing ? $t('documents.updateCitation') : $t('documents.insert') }}</Button>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
