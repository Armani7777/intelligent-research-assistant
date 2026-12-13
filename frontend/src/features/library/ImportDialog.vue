<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { FileUp, Loader2, CheckCircle2 } from 'lucide-vue-next'
import Drawer from '@/components/ui/Drawer.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import { commitImport, formatFromFilename, previewImport, useLibraryStore, type ExportFormat, type ImportPreview, type ImportReport } from '@/lib/library'
import { useProjectsStore } from '@/lib/projects'
import { ApiError } from '@/lib/api/client'
import { useI18n } from 'vue-i18n'

const open = defineModel<boolean>('open', { default: false })
const props = defineProps<{ collectionId?: string | null }>()
const emit = defineEmits<{ imported: [ImportReport] }>()
const { t } = useI18n()
const lib = useLibraryStore()
const projects = useProjectsStore()
const MAX_BYTES = 5_000_000

const file = ref<File | null>(null)
const format = ref<ExportFormat>('bibtex')
const preview = ref<ImportPreview | null>(null)
const report = ref<ImportReport | null>(null)
const error = ref('')
const busy = ref(false)
const skip = ref<Set<number>>(new Set())
const targetCollection = ref<string>('')
const targetProject = ref<string>('')

function reset() {
  file.value = null; preview.value = null; report.value = null; error.value = ''; skip.value = new Set()
  targetCollection.value = props.collectionId ?? ''; targetProject.value = ''
}
watch(open, (v) => v && reset())

function pick(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0] ?? null
  error.value = ''
  preview.value = null
  file.value = f
  if (f) format.value = formatFromFilename(f.name) ?? format.value
}
async function runPreview() {
  if (!file.value) return
  if (file.value.size > MAX_BYTES) { error.value = t('import.tooLarge'); return }
  busy.value = true
  error.value = ''
  try {
    preview.value = await previewImport(format.value, file.value.name, await file.value.text())
    skip.value = new Set()
  } catch (e) {
    error.value = e instanceof ApiError ? (e.body.fields.content?.[0] ?? e.body.message) : String(e)
  } finally { busy.value = false }
}
const importable = computed(() => (preview.value?.entries ?? []).filter((x) => x.status === 'new' && !skip.value.has(x.index)).length)
function toggle(i: number) { const s = new Set(skip.value); if (s.has(i)) s.delete(i)
  else s.add(i)
  skip.value = s }
async function commit() {
  if (!preview.value) return
  busy.value = true
  try {
    report.value = await commitImport(preview.value.id, { skip: [...skip.value], collection_id: targetCollection.value || null, project_id: targetProject.value || null })
    lib.changed()
    emit('imported', report.value)
  } catch (e) {
    error.value = e instanceof ApiError ? e.body.message : String(e)
  } finally { busy.value = false }
}
const tone = { new: 'success', duplicate_in_library: 'warning', duplicate_in_file: 'warning', error: 'error' } as const
</script>
<template>
  <Drawer v-model:open="open" :title="$t('import.title')" :description="$t('import.description')">
    <div v-if="report" class="flex flex-col items-start gap-3" data-testid="import-report" role="status">
      <CheckCircle2 class="size-8 text-success" aria-hidden="true" />
      <p class="font-medium">{{ $t('import.done', { n: report.created_papers + report.linked_existing }) }}</p>
      <ul class="text-sm text-muted">
        <li>{{ $t('import.linked', { n: report.linked_existing }) }}</li>
        <li>{{ $t('import.created', { n: report.created_papers }) }}</li>
        <li>{{ $t('import.skipped', { n: report.skipped }) }}</li>
      </ul>
      <p class="text-xs text-muted">{{ $t('import.privateNote') }}</p>
    </div>
    <div v-else class="flex flex-col gap-4">
      <div class="flex flex-wrap items-end gap-3">
        <label class="flex min-w-0 flex-1 flex-col gap-1 text-sm font-medium">{{ $t('import.file') }}
          <input type="file" accept=".bib,.bibtex,.ris,.csv,text/csv" class="text-sm file:mr-3 file:h-9 file:rounded-md file:border file:border-border-strong file:bg-surface file:px-3 file:text-sm" data-testid="import-file" @change="pick" />
        </label>
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('import.format') }}
          <select v-model="format" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm">
            <option value="bibtex">BibTeX (.bib)</option><option value="ris">RIS (.ris)</option><option value="csv">CSV</option>
          </select>
        </label>
        <Button variant="secondary" :disabled="!file || busy" data-testid="import-preview" @click="runPreview"><Loader2 v-if="busy && !preview" class="animate-spin" /><FileUp v-else />{{ $t('import.preview') }}</Button>
      </div>
      <p class="text-xs text-muted">{{ $t('import.hint') }}</p>
      <p v-if="error" class="rounded-md border border-error/40 bg-error-soft p-3 text-sm text-error" role="alert">{{ error }}</p>

      <template v-if="preview">
        <div class="flex flex-wrap gap-2 text-sm" data-testid="import-counts">
          <Badge tone="success">{{ $t('import.status.new') }}: {{ preview.counts.new }}</Badge>
          <Badge tone="warning">{{ $t('import.status.duplicate_in_library') }}: {{ preview.counts.duplicate_in_library }}</Badge>
          <Badge tone="warning">{{ $t('import.status.duplicate_in_file') }}: {{ preview.counts.duplicate_in_file }}</Badge>
          <Badge tone="error">{{ $t('import.status.error') }}: {{ preview.counts.error }}</Badge>
        </div>
        <div class="max-h-[45vh] overflow-auto rounded-md border border-border">
          <table class="w-full text-sm">
            <thead class="sticky top-0 bg-surface-muted text-left text-xs text-muted"><tr><th class="w-8 px-2 py-1.5"><span class="sr-only">{{ $t('common.select') }}</span></th><th class="px-2 py-1.5">{{ $t('common.title') }}</th><th class="px-2 py-1.5">{{ $t('common.status') }}</th></tr></thead>
            <tbody class="divide-y divide-border">
              <tr v-for="e in preview.entries" :key="e.index">
                <td class="px-2 py-1.5 align-top"><input v-if="e.status === 'new'" type="checkbox" class="size-4 accent-[var(--primary)]" :checked="!skip.has(e.index)" :aria-label="`${$t('import.include')}: ${e.title}`" @change="toggle(e.index)" /></td>
                <td class="px-2 py-1.5"><span class="line-clamp-2" :class="!e.title && 'italic text-muted'">{{ e.title || $t('import.noTitle') }}</span><span class="block text-xs text-muted">{{ e.authors.slice(0, 2).join('; ') }}<template v-if="e.year"> · {{ e.year }}</template><template v-if="e.doi"> · {{ e.doi }}</template><template v-if="e.arxiv_id"> · arXiv:{{ e.arxiv_id }}</template></span></td>
                <td class="px-2 py-1.5 align-top"><Badge :tone="tone[e.status]">{{ $t(`import.status.${e.status}`) }}</Badge><span v-if="e.error" class="mt-1 block text-xs text-error">{{ e.error }}</span><span v-else-if="e.status === 'new' && e.paper_id" class="mt-1 block text-xs text-muted">{{ $t('import.matched') }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('import.toCollection') }}
            <select v-model="targetCollection" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm"><option value="">{{ $t('import.none') }}</option><option v-for="c in lib.collections" :key="c.id" :value="c.id">{{ c.name }}</option></select>
          </label>
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('import.toProject') }}
            <select v-model="targetProject" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm"><option value="">{{ $t('import.none') }}</option><option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option></select>
          </label>
        </div>
      </template>
    </div>
    <template #footer>
      <Button v-if="report" @click="open = false">{{ $t('common.close') }}</Button>
      <template v-else>
        <Button variant="ghost" @click="open = false">{{ $t('common.cancel') }}</Button>
        <Button :disabled="!preview || !importable || busy" data-testid="import-commit" @click="commit"><Loader2 v-if="busy && preview" class="animate-spin" />{{ $t('import.commit', { n: importable }) }}</Button>
      </template>
    </template>
  </Drawer>
</template>
