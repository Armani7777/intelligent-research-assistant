<script setup lang="ts">
import { ref, watch } from 'vue'
import { ExternalLink, FileText, Trash2, X } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ItemNotes from '@/features/notes/ItemNotes.vue'
import FileAttachments from '@/features/reader/FileAttachments.vue'
import Recommendations from '@/features/recommendations/Recommendations.vue'
import { deleteItem, READING_STATUSES, updateItem, useLibraryStore, type LibraryItem } from '@/lib/library'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ item: LibraryItem }>()
const emit = defineEmits<{ updated: [LibraryItem]; deleted: [string]; close: [] }>()
const { t } = useI18n()
const lib = useLibraryStore()
const projects = useProjectsStore()
const tagInput = ref('')
const confirm = ref(false)
watch(() => props.item.id, () => (tagInput.value = ''))

async function patch(body: Parameters<typeof updateItem>[1]) {
  try {
    emit('updated', await updateItem(props.item.id, body))
    lib.changed()
  } catch (e) { toast(String(e), 'error') }
}
function addTag() {
  const names = tagInput.value.split(',').map((s) => s.trim()).filter(Boolean)
  if (!names.length) return
  tagInput.value = ''
  void patch({ tags: [...props.item.tags.map((x) => x.name), ...names] })
}
const removeTag = (id: string) => patch({ tags: props.item.tags.filter((x) => x.id !== id).map((x) => x.name) })
function toggleIn(kind: 'collection_ids' | 'project_ids', id: string, on: boolean) {
  const cur = (kind === 'collection_ids' ? props.item.collections : props.item.projects).map((x) => x.id)
  void patch({ [kind]: on ? [...cur, id] : cur.filter((x) => x !== id) })
}
async function remove() {
  try {
    await deleteItem(props.item.id)
    emit('deleted', props.item.id)
    lib.changed()
    toast(t('library.deletedOne'))
  } catch (e) { toast(String(e), 'error') }
}
</script>
<template>
  <div class="flex flex-col gap-5" data-testid="item-panel">
    <div class="flex items-start gap-2">
      <div class="min-w-0 flex-1">
        <h2 class="font-semibold leading-snug">{{ item.paper.title }}</h2>
        <p class="mt-1 text-xs text-muted">{{ item.paper.authors.join(', ') || $t('common.unknown') }}<template v-if="item.paper.authors_total > item.paper.authors.length"> +{{ item.paper.authors_total - item.paper.authors.length }}</template></p>
        <p class="mt-1 text-xs text-muted">{{ item.paper.year ?? $t('common.unknown') }} · {{ item.paper.venue ?? $t('paper.venueUnknown') }}</p>
        <div class="mt-2 flex flex-wrap gap-1"><Badge v-for="s in item.paper.sources" :key="s">{{ s === 'import' ? $t('library.privateImport') : s }}</Badge></div>
      </div>
      <Button variant="ghost" size="icon-sm" :aria-label="$t('common.close')" @click="emit('close')"><X /></Button>
    </div>
    <div class="flex flex-wrap gap-2">
      <Button as="RouterLink" size="sm" variant="secondary" :to="`/app/papers/${item.paper.id}`"><FileText />{{ $t('paper.details') }}</Button>
      <Button v-if="item.paper.oa_url" as="a" size="sm" variant="ghost" :href="item.paper.oa_url" target="_blank" rel="noopener noreferrer"><ExternalLink />{{ $t('paper.openAccessLink') }}</Button>
    </div>

    <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('library.readingStatus') }}
      <select :value="item.status" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="item-status" @change="patch({ status: ($event.target as HTMLSelectElement).value as LibraryItem['status'] })">
        <option v-for="s in READING_STATUSES" :key="s" :value="s">{{ $t(`library.status.${s}`) }}</option>
      </select>
    </label>

    <div>
      <p class="text-sm font-medium">{{ $t('library.tags') }}</p>
      <div class="mt-1 flex flex-wrap gap-1">
        <span v-for="tg in item.tags" :key="tg.id" class="inline-flex items-center gap-1 rounded-sm bg-surface-muted px-1.5 py-0.5 text-xs">{{ tg.name }}<button class="rounded-sm text-muted hover:text-fg" :aria-label="`${$t('library.removeTag')}: ${tg.name}`" @click="removeTag(tg.id)"><X class="size-3" /></button></span>
      </div>
      <form class="mt-2 flex gap-2" @submit.prevent="addTag">
        <label class="sr-only" for="tag-input">{{ $t('library.addTag') }}</label>
        <input id="tag-input" v-model="tagInput" maxlength="120" :placeholder="$t('library.tagPlaceholder')" class="h-8 min-w-0 flex-1 rounded-md border border-border-strong bg-surface px-2 text-sm placeholder:text-muted" data-testid="tag-input" />
        <Button type="submit" size="sm" variant="secondary" :disabled="!tagInput.trim()">{{ $t('library.addTag') }}</Button>
      </form>
    </div>

    <fieldset>
      <legend class="text-sm font-medium">{{ $t('library.collections') }}</legend>
      <p v-if="!lib.collections.length" class="mt-1 text-xs text-muted">{{ $t('library.noCollections') }}</p>
      <label v-for="c in lib.collections" :key="c.id" class="mt-1 flex items-center gap-2 text-sm"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="item.collections.some((x) => x.id === c.id)" @change="toggleIn('collection_ids', c.id, ($event.target as HTMLInputElement).checked)" />{{ c.name }}</label>
    </fieldset>

    <fieldset>
      <legend class="text-sm font-medium">{{ $t('projects.title') }}</legend>
      <p v-if="!projects.active.length" class="mt-1 text-xs text-muted">{{ $t('overview.emptyTitle') }}</p>
      <label v-for="p in projects.active" :key="p.id" class="mt-1 flex items-center gap-2 text-sm"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="item.projects.some((x) => x.id === p.id)" @change="toggleIn('project_ids', p.id, ($event.target as HTMLInputElement).checked)" />{{ p.title }}</label>
    </fieldset>

    <FileAttachments :item-id="item.id" />

    <ItemNotes :item-id="item.id" />

    <div>
      <h2 class="mb-2 text-sm font-semibold">{{ $t('recs.similar') }}</h2>
      <Recommendations :key="item.id" :seed-item-ids="[item.id]" :k="5" compact />
    </div>

    <Button variant="ghost" size="sm" class="self-start text-error" @click="confirm = true"><Trash2 />{{ $t('library.deleteEntry') }}</Button>
    <ConfirmDialog v-model:open="confirm" :title="$t('library.deleteOneTitle')" :body="$t('library.deleteBody')" :confirm-label="$t('library.deleteEntry')" @confirm="remove" />
  </div>
</template>
