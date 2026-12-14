<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Columns3, Download, FileSearch, ListPlus, Quote, Settings2, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import Drawer from '@/components/ui/Drawer.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { ApiError } from '@/lib/api/client'
import {
  addColumn, addEntries, decide, deleteColumn, DECISIONS, exportUrl, getReview, listColumns, listEntries, putCell,
  removeEntry, updateColumn, updateReview, type Cell, type Column, type ColumnKind, type Decision, type Entry, type Review,
} from '@/lib/reviews'
import { useWorkspaceStore } from '@/lib/workspace'
import { toast } from '@/lib/toast'
import EvidenceDrawer from './EvidenceDrawer.vue'

const route = useRoute()
const { t } = useI18n()
const id = computed(() => String(route.params.id))
const state = ref<'loading' | 'ready' | 'notfound' | 'error'>('loading')
const err = ref({ message: '', rid: '' })
const review = ref<Review | null>(null)
const entries = ref<Entry[]>([])
const columns = ref<Column[]>([])
const filter = ref<'all' | Decision>('all')
const q = ref('')

const colOpen = ref(false)
const colEdit = ref<Column | null>(null)
const colForm = ref({ name: '', kind: 'text' as ColumnKind, choices: '' })
const colErr = ref('')
const setupOpen = ref(false)
const setup = ref({ title: '', question: '', criteria: '', reasons: '' })
const setupErr = ref('')
const evidence = ref<{ open: boolean; entry: Entry | null; column: Column | null }>({ open: false, entry: null, column: null })
const toRemove = ref<Entry | null>(null)
const toDeleteCol = ref<Column | null>(null)

function fail(e: unknown) { toast(e instanceof ApiError ? Object.values(e.body.fields).flat()[0] ?? e.body.message : String(e), 'error') }

async function load() {
  state.value = 'loading'
  try {
    const [r, es, cs] = await Promise.all([getReview(id.value), listEntries(id.value), listColumns(id.value)])
    review.value = r
    entries.value = es
    columns.value = cs
    useWorkspaceStore().setProject(r.project.id)
    state.value = 'ready'
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) state.value = 'notfound'
    else { err.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }; state.value = 'error' }
  }
}
watch(id, load, { immediate: true })
async function refreshCounts() { if (review.value) review.value = await getReview(review.value.id) }

const shown = computed(() => entries.value.filter((e) => (filter.value === 'all' || e.decision === filter.value) && (!q.value.trim() || e.item.title.toLowerCase().includes(q.value.trim().toLowerCase()))))
const tabs = computed(() => [{ key: 'all' as const, n: review.value?.counts.total ?? 0 }, ...DECISIONS.map((d) => ({ key: d, n: (review.value?.counts as Record<string, number> | undefined)?.[d] ?? 0 }))])

function replace(e: Entry) { entries.value = entries.value.map((x) => (x.id === e.id ? e : x)) }
async function setDecision(e: Entry, d: Decision) {
  if (d === 'excluded') { replace({ ...e, decision: d, reason: '' }); return } // wait for the reason
  try { replace(await decide(e.id, { decision: d })); await refreshCounts() } catch (x) { fail(x) }
}
async function setReason(e: Entry, reason: string) {
  try { replace(await decide(e.id, { decision: 'excluded', reason })); await refreshCounts() } catch (x) { fail(x) }
}
async function saveNote(e: Entry, note: string) {
  if (note === e.note) return
  try { replace(await decide(e.id, { note })) } catch (x) { fail(x) }
}
async function addFromProject() {
  try {
    const r = await addEntries(id.value, { from_project: true })
    toast(t('reviews.added', { n: r.added }))
    entries.value = await listEntries(id.value)
    await refreshCounts()
  } catch (x) { fail(x) }
}
async function remove() {
  const e = toRemove.value
  if (!e) return
  try { await removeEntry(e.id); entries.value = entries.value.filter((x) => x.id !== e.id); await refreshCounts() } catch (x) { fail(x) }
}

function cellOf(e: Entry, c: Column) { return e.cells[c.id] as Cell | undefined }
async function saveCell(e: Entry, c: Column, value: string) {
  const cur = cellOf(e, c)
  if ((cur?.value ?? '') === value.trim()) return
  try {
    const cell = await putCell(e.id, c.id, value, cur?.evidence ? { file_id: cur.evidence.file_id!, page: cur.evidence.page, quote: cur.evidence.quote } : null)
    const cells = { ...e.cells }
    if (cell) cells[c.id] = cell
    else delete cells[c.id]
    replace({ ...e, cells })
  } catch (x) { fail(x); replace({ ...e }) }
}
function onEvidence(cell: Cell | null) {
  const { entry, column } = evidence.value
  if (!entry || !column) return
  const fresh = entries.value.find((x) => x.id === entry.id)!
  const cells = { ...fresh.cells }
  if (cell) cells[column.id] = cell
  else delete cells[column.id]
  replace({ ...fresh, cells })
}

function openColumn(c: Column | null) {
  colEdit.value = c
  colForm.value = c ? { name: c.name, kind: c.kind, choices: c.choices.join('\n') } : { name: '', kind: 'text', choices: '' }
  colErr.value = ''
  colOpen.value = true
}
async function saveColumn() {
  const body = { name: colForm.value.name.trim(), kind: colForm.value.kind, choices: colForm.value.choices.split('\n').map((x) => x.trim()).filter(Boolean) }
  try {
    if (colEdit.value) { const c = await updateColumn(colEdit.value.id, body); columns.value = columns.value.map((x) => (x.id === c.id ? c : x)) }
    else columns.value = [...columns.value, await addColumn(id.value, body)]
    colOpen.value = false
  } catch (x) { colErr.value = x instanceof ApiError ? Object.values(x.body.fields).flat()[0] ?? x.body.message : String(x) }
}
async function removeColumn() {
  const c = toDeleteCol.value
  if (!c) return
  try {
    await deleteColumn(c.id)
    columns.value = columns.value.filter((x) => x.id !== c.id)
    entries.value = entries.value.map((e) => { const cells = { ...e.cells }; delete cells[c.id]; return { ...e, cells } })
    colOpen.value = false
  } catch (x) { fail(x) }
}
function openSetup() {
  const r = review.value!
  setup.value = { title: r.title, question: r.question, criteria: r.criteria, reasons: r.exclusion_reasons.join('\n') }
  setupErr.value = ''
  setupOpen.value = true
}
async function saveSetup() {
  try {
    review.value = await updateReview(id.value, { title: setup.value.title.trim(), question: setup.value.question, criteria: setup.value.criteria, exclusion_reasons: setup.value.reasons.split('\n').map((x) => x.trim()).filter(Boolean) })
    setupOpen.value = false
  } catch (x) { setupErr.value = x instanceof ApiError ? Object.values(x.body.fields).flat()[0] ?? x.body.message : String(x) }
}
const tone = { pending: 'neutral', included: 'success', maybe: 'warning', excluded: 'error' } as const
</script>

<template>
  <div class="flex flex-col gap-4 p-4 md:p-6">
    <div v-if="state === 'loading'" aria-busy="true"><Skeleton class="h-6 w-1/3" /><Skeleton class="mt-4 h-64 w-full" /></div>
    <EmptyState v-else-if="state === 'notfound'" :icon="FileSearch" :title="$t('reviews.notFound')" :body="$t('reviews.notFoundBody')"><Button as="RouterLink" to="/app/reviews" variant="secondary">{{ $t('reviews.title') }}</Button></EmptyState>
    <ErrorState v-else-if="state === 'error'" :title="$t('states.errorTitle')" :body="err.message" :request-id="err.rid" @retry="load" />
    <template v-else-if="review">
      <header class="flex flex-wrap items-start gap-3">
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/app/projects/${review.project.id}?tab=reviews`" class="text-sm text-muted hover:text-fg">{{ review.project.title }}</RouterLink>
          <h1 class="text-xl font-semibold">{{ review.title }}</h1>
          <p v-if="review.question" class="mt-1 text-sm text-muted">{{ review.question }}</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" @click="addFromProject"><ListPlus />{{ $t('reviews.addFromProject') }}</Button>
          <Button variant="secondary" size="sm" @click="openColumn(null)"><Columns3 />{{ $t('reviews.addColumn') }}</Button>
          <Button variant="ghost" size="sm" @click="openSetup"><Settings2 />{{ $t('reviews.setup') }}</Button>
          <Button as="a" :href="exportUrl(review.id)" download variant="ghost" size="sm"><Download />{{ $t('reviews.exportCsv') }}</Button>
        </div>
      </header>

      <section class="grid grid-cols-2 gap-2 sm:grid-cols-5" :aria-label="$t('reviews.summary')">
        <div v-for="tb in tabs" :key="tb.key" class="rounded-md border border-border bg-surface px-3 py-2">
          <p class="text-xs text-muted">{{ $t(`reviews.decisions.${tb.key}`) }}</p><p class="text-lg font-semibold tabular-nums">{{ tb.n }}</p>
        </div>
      </section>
      <p v-if="Object.keys(review.counts.excluded_by_reason).length" class="-mt-2 text-xs text-muted">
        {{ $t('reviews.excludedBecause') }} <span v-for="(n, r, i) in review.counts.excluded_by_reason" :key="r">{{ i ? ' · ' : '' }}{{ r }}: {{ n }}</span>
      </p>

      <div class="flex flex-wrap items-center gap-2">
        <div class="flex flex-wrap rounded-md border border-border-strong p-0.5 text-sm" role="radiogroup" :aria-label="$t('reviews.filter')">
          <button v-for="tb in tabs" :key="tb.key" type="button" role="radio" :aria-checked="filter === tb.key" class="rounded px-2.5 py-1" :class="filter === tb.key ? 'bg-primary-soft font-medium text-primary' : 'text-muted'" @click="filter = tb.key">{{ $t(`reviews.decisions.${tb.key}`) }} ({{ tb.n }})</button>
        </div>
        <Input v-model="q" type="search" class="h-9 max-w-xs" :placeholder="$t('reviews.searchTitles')" :aria-label="$t('reviews.searchTitles')" />
      </div>

      <EmptyState v-if="!entries.length" :title="$t('reviews.noEntries')" :body="$t('reviews.noEntriesBody')" />
      <div v-else class="overflow-x-auto rounded-lg border border-border bg-surface" data-testid="review-table">
        <table class="w-full min-w-[760px] border-collapse text-sm">
          <caption class="sr-only">{{ $t('reviews.tableCaption') }}</caption>
          <thead class="bg-surface-muted text-left text-xs text-muted">
            <tr>
              <th scope="col" class="sticky left-0 z-10 min-w-64 bg-surface-muted px-3 py-2">{{ $t('reviews.paper') }}</th>
              <th scope="col" class="min-w-52 px-3 py-2">{{ $t('reviews.screening') }}</th>
              <th v-for="c in columns" :key="c.id" scope="col" class="min-w-48 px-3 py-2">
                <button type="button" class="inline-flex items-center gap-1 rounded hover:text-fg" :aria-label="$t('reviews.editColumn', { name: c.name })" @click="openColumn(c)">{{ c.name }} <span class="font-normal">· {{ $t(`reviews.kinds.${c.kind}`) }}</span></button>
              </th>
              <th scope="col" class="w-10 px-2 py-2"><span class="sr-only">{{ $t('common.more') }}</span></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="e in shown" :key="e.id" class="align-top">
              <th scope="row" class="sticky left-0 z-10 bg-surface px-3 py-2 text-left font-normal">
                <span class="line-clamp-2 font-medium">{{ e.item.title }}</span>
                <span class="text-xs text-muted">{{ [e.item.authors[0] ? e.item.authors[0] + (e.item.authors.length > 1 ? ' et al.' : '') : '', e.item.year].filter(Boolean).join(' · ') }}</span>
                <Badge v-if="e.item.files.length" class="ml-1">PDF</Badge>
              </th>
              <td class="px-3 py-2">
                <div class="flex flex-col gap-1.5">
                  <Select :model-value="e.decision" :options="DECISIONS.map((d) => ({ value: d, label: $t(`reviews.decisions.${d}`) }))" class="h-8" :aria-label="$t('reviews.decisionFor', { title: e.item.title })" @update:model-value="(v) => setDecision(e, v as Decision)" />
                  <Select v-if="e.decision === 'excluded'" :model-value="e.reason" :options="[{ value: '', label: $t('reviews.chooseReason') }, ...review.exclusion_reasons.map((r) => ({ value: r, label: r }))]" class="h-8" :class="!e.reason ? 'border-error' : ''" :aria-label="$t('reviews.reasonFor', { title: e.item.title })" @update:model-value="(v) => v && setReason(e, String(v))" />
                  <Badge v-else :tone="tone[e.decision]" class="w-fit">{{ $t(`reviews.decisions.${e.decision}`) }}</Badge>
                  <input :value="e.note" maxlength="2000" class="h-8 rounded-md border border-transparent bg-transparent px-1 text-xs hover:border-border focus:border-border-strong" :placeholder="$t('reviews.notePlaceholder')" :aria-label="$t('reviews.noteFor', { title: e.item.title })" @change="saveNote(e, ($event.target as HTMLInputElement).value)" />
                </div>
              </td>
              <td v-for="c in columns" :key="c.id" class="px-3 py-2">
                <div class="flex flex-col gap-1">
                  <select v-if="c.kind === 'choice'" :value="cellOf(e, c)?.value ?? ''" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm" :aria-label="`${c.name}: ${e.item.title}`" @change="saveCell(e, c, ($event.target as HTMLSelectElement).value)">
                    <option value="">—</option><option v-for="o in c.choices" :key="o" :value="o">{{ o }}</option>
                  </select>
                  <input v-else :value="cellOf(e, c)?.value ?? ''" :inputmode="c.kind === 'number' ? 'decimal' : undefined" maxlength="5000" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm" :aria-label="`${c.name}: ${e.item.title}`" @change="saveCell(e, c, ($event.target as HTMLInputElement).value)" />
                  <button type="button" class="inline-flex w-fit items-center gap-1 rounded text-xs" :class="cellOf(e, c)?.evidence ? 'text-primary' : 'text-muted hover:text-fg'" :aria-label="$t('reviews.evidenceFor', { column: c.name, title: e.item.title })" @click="evidence = { open: true, entry: e, column: c }">
                    <Quote class="size-3" />{{ cellOf(e, c)?.evidence ? $t('reviews.pageN', { n: cellOf(e, c)!.evidence!.page }) : $t('reviews.addEvidence') }}
                  </button>
                </div>
              </td>
              <td class="px-2 py-2"><Button variant="ghost" size="icon-sm" :aria-label="$t('reviews.removeFromReview', { title: e.item.title })" @click="toRemove = e"><Trash2 /></Button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-xs text-muted">{{ $t('reviews.manualNote') }}</p>

      <Drawer v-model:open="colOpen" :title="colEdit ? $t('reviews.editColumnTitle') : $t('reviews.addColumn')">
        <form id="col-form" class="flex flex-col gap-3" @submit.prevent="saveColumn">
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.columnName') }}<Input v-model="colForm.name" maxlength="80" required /></label>
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.columnKind') }}<Select v-model="colForm.kind" :options="(['text', 'number', 'choice'] as const).map((k) => ({ value: k, label: $t(`reviews.kinds.${k}`) }))" /></label>
          <label v-if="colForm.kind === 'choice'" class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.choices') }}<textarea v-model="colForm.choices" rows="4" class="rounded-md border border-border-strong bg-surface px-3 py-2 text-sm" /></label>
          <p v-if="colErr" class="text-sm text-error" role="alert">{{ colErr }}</p>
        </form>
        <template #footer>
          <Button v-if="colEdit" variant="ghost" class="text-error" @click="toDeleteCol = colEdit">{{ $t('reviews.deleteColumn') }}</Button>
          <span class="flex-1" />
          <Button variant="secondary" @click="colOpen = false">{{ $t('common.cancel') }}</Button>
          <Button type="submit" form="col-form">{{ $t('common.save') }}</Button>
        </template>
      </Drawer>
      <Drawer v-model:open="setupOpen" :title="$t('reviews.setup')" :description="$t('reviews.setupHint')">
        <form id="setup-form" class="flex flex-col gap-3" @submit.prevent="saveSetup">
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.reviewTitle') }}<Input v-model="setup.title" maxlength="200" required /></label>
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.question') }}<textarea v-model="setup.question" rows="2" maxlength="2000" class="rounded-md border border-border-strong bg-surface px-3 py-2 text-sm" /></label>
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.criteria') }}<textarea v-model="setup.criteria" rows="5" maxlength="5000" class="rounded-md border border-border-strong bg-surface px-3 py-2 text-sm" /></label>
          <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.reasons') }}<textarea v-model="setup.reasons" rows="6" class="rounded-md border border-border-strong bg-surface px-3 py-2 text-sm" /></label>
          <p v-if="setupErr" class="text-sm text-error" role="alert">{{ setupErr }}</p>
        </form>
        <template #footer><Button variant="secondary" @click="setupOpen = false">{{ $t('common.cancel') }}</Button><Button type="submit" form="setup-form">{{ $t('common.save') }}</Button></template>
      </Drawer>
      <EvidenceDrawer v-model:open="evidence.open" :entry="evidence.entry" :column="evidence.column" @saved="onEvidence" />
      <ConfirmDialog :open="!!toRemove" :title="$t('reviews.removeTitle')" :body="$t('reviews.removeBody')" :confirm-label="$t('reviews.remove')" @update:open="(o: boolean) => { if (!o) toRemove = null }" @confirm="remove" />
      <ConfirmDialog :open="!!toDeleteCol" :title="$t('reviews.deleteColumnTitle')" :body="$t('reviews.deleteColumnBody')" :confirm-label="$t('reviews.deleteColumn')" @update:open="(o: boolean) => { if (!o) toDeleteCol = null }" @confirm="removeColumn" />
    </template>
  </div>
</template>
