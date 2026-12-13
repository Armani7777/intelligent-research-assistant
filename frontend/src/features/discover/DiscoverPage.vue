<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ChevronLeft, ChevronRight, Eye, Info, LayoutList, Search, SearchX, Table2, Database, Globe, BookmarkPlus } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Select from '@/components/ui/Select.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import PaperPreview from './PaperPreview.vue'
import SaveToLibrary from '@/features/library/SaveToLibrary.vue'
import { bulkSave, useLibraryStore } from '@/lib/library'
import { useWorkspaceStore } from '@/lib/workspace'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'
import { ApiError } from '@/lib/api/client'
import { authorLine, searchPapers, type PaperSummary, type SearchParams, type SearchResponse } from '@/lib/papers'

defineOptions({ name: 'DiscoverPage' })
const { t, d } = useI18n()
const route = useRoute()
const router = useRouter()

// Every filter lives in the URL: deep links, reload and back navigation restore the same search.
const qs = computed(() => route.query)
const str = (k: string) => (qs.value[k] ? String(qs.value[k]) : '')
const query = computed(() => str('q'))
const source = computed(() => (str('source') === 'local' ? 'local' : 'openalex'))
const page = computed(() => Math.max(1, Number(str('page')) || 1))
const view = computed(() => (str('view') === 'table' ? 'table' : 'list'))
function setQuery(patch: Record<string, string | undefined>, resetPage = true) {
  const next = { ...route.query, ...patch } as Record<string, string | undefined>
  if (resetPage && !('page' in patch)) delete next.page
  for (const k of Object.keys(next)) if (!next[k]) delete next[k]
  router.push({ query: next })
}

const draft = ref(query.value)
watch(query, (v) => (draft.value = v))
function submit() { setQuery({ q: draft.value.trim() || undefined }) }

const state = ref<'idle' | 'loading' | 'ok' | 'error'>('idle')
const data = ref<SearchResponse | null>(null)
const err = ref<{ code: string; message: string; rid: string }>({ code: '', message: '', rid: '' })
let seq = 0
async function run() {
  if (!query.value) { state.value = 'idle'; data.value = null; return }
  const mine = ++seq
  state.value = 'loading'
  const params: SearchParams = { q: query.value, source: source.value, page: page.value, sort: (str('sort') || 'relevance') as SearchParams['sort'] }
  if (str('from')) params.year_from = Number(str('from'))
  if (str('to')) params.year_to = Number(str('to'))
  if (str('type') && source.value === 'openalex') params.type = str('type')
  if (str('oa') === '1') params.oa = true
  try {
    const r = await searchPapers(params)
    if (mine !== seq) return // a newer search superseded this one
    data.value = r
    state.value = 'ok'
  } catch (e) {
    if (mine !== seq) return
    err.value = e instanceof ApiError ? { code: e.body.code, message: e.body.message, rid: e.body.request_id } : { code: 'network', message: t('discover.networkError'), rid: '' }
    state.value = 'error'
  }
}
watch(() => [route.path, route.query.q, route.query.source, route.query.page, route.query.sort, route.query.from, route.query.to, route.query.type, route.query.oa], () => {
  if (route.path === '/app/discover') run()
}, { immediate: true })

const totalPages = computed(() => (data.value?.total ? Math.min(400, Math.ceil(data.value.total / data.value.per_page)) : 1))
const selected = ref<Set<string>>(new Set())
watch(data, () => (selected.value = new Set()))
function toggle(id: string) {
  const s = new Set(selected.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s
}
const allSelected = computed(() => !!data.value?.results.length && data.value.results.every((p) => selected.value.has(p.id)))
const wsStore = useWorkspaceStore()
const projStore = useProjectsStore()
const libStore = useLibraryStore()
const bulkBusy = ref(false)
function markSaved(paperId: string, itemId: string) {
  if (data.value) data.value = { ...data.value, results: data.value.results.map((x) => (x.id === paperId ? { ...x, library_item_id: itemId } : x)) }
}
async function saveSelected() {
  bulkBusy.value = true
  const ids = [...selected.value]
  try {
    const project = await projStore.contextProject(wsStore.projectId)
    const r = await bulkSave({ paper_ids: ids, project_id: project?.id ?? null })
    ids.forEach((id, i) => markSaved(id, r.item_ids[i]!))
    libStore.changed()
    toast(t('library.bulkSaved', { n: r.saved, created: r.created }) + (project ? ` · ${project.title}` : ''), 'success')
    selected.value = new Set()
  } catch (e) {
    toast(String(e), 'error')
  } finally {
    bulkBusy.value = false
  }
}
function toggleAll() { selected.value = allSelected.value ? new Set() : new Set(data.value?.results.map((p) => p.id)) }

const previewOpen = ref(false)
const previewPaper = ref<PaperSummary | null>(null)
function preview(p: PaperSummary) { previewPaper.value = p; previewOpen.value = true }

const missingLabel = (m: string[]) => m.map((x) => t(`paper.missingField.${x}`)).join(', ')
const yearOptions = computed(() => [{ value: '', label: t('discover.anyYear') }, ...[2026, 2025, 2024, 2023, 2022, 2020, 2015, 2010].map((y) => ({ value: String(y), label: String(y) }))])
const typeOptions = computed(() => [{ value: '', label: t('discover.anyType') }, ...['article', 'preprint', 'review', 'book-chapter', 'dissertation', 'dataset'].map((v) => ({ value: v, label: t(`discover.types.${v}`) }))])
const sortOptions = computed(() => [{ value: 'relevance', label: t('discover.sortRelevance') }, { value: 'date', label: t('discover.sortDate') }, { value: 'citations', label: t('discover.sortCitations') }])
const budgetText = computed(() => {
  const b = data.value?.budget
  return b ? `$${b.spent_today_usd.toFixed(3)} / $${b.limit_usd.toFixed(2)}` : ''
})
const errorTitle = computed(() => ({ budget_exhausted: t('discover.errBudget'), provider_rate_limited: t('discover.errRate'), validation_error: t('discover.errInvalid') } as Record<string, string>)[err.value.code] ?? t('discover.error'))
</script>

<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('discover.title')" :prototype="false" />

    <form role="search" class="flex flex-col gap-2 sm:flex-row" @submit.prevent="submit">
      <label for="dq" class="sr-only">{{ $t('discover.placeholder') }}</label>
      <input id="dq" v-model="draft" maxlength="300" class="h-10 flex-1 rounded-md border border-border-strong bg-surface px-3 text-[15px] placeholder:text-muted" :placeholder="$t('discover.placeholder')" />
      <Button type="submit" class="h-10" :disabled="!draft.trim()"><Search />{{ $t('discover.submit') }}</Button>
    </form>

    <div class="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-surface p-3" role="group" :aria-label="$t('discover.filters')">
      <div role="radiogroup" :aria-label="$t('discover.scope')" class="flex flex-col gap-1 text-xs font-medium text-muted">
        {{ $t('discover.scope') }}
        <div class="inline-flex h-9 rounded-md border border-border-strong p-0.5">
          <button type="button" role="radio" :aria-checked="source === 'openalex'" class="inline-flex items-center gap-1.5 rounded-sm px-2.5 text-sm text-muted aria-checked:bg-primary-soft aria-checked:text-primary" data-testid="source-openalex" @click="setQuery({ source: undefined })"><Globe class="size-4" />OpenAlex</button>
          <button type="button" role="radio" :aria-checked="source === 'local'" class="inline-flex items-center gap-1.5 rounded-sm px-2.5 text-sm text-muted aria-checked:bg-primary-soft aria-checked:text-primary" data-testid="source-local" @click="setQuery({ source: 'local', type: undefined })"><Database class="size-4" />{{ $t('discover.scopeLocal') }}</button>
        </div>
      </div>
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.yearFrom') }}<Select :model-value="str('from')" :options="yearOptions" @update:model-value="(v) => setQuery({ from: v })" /></label>
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.yearTo') }}<Select :model-value="str('to')" :options="yearOptions" @update:model-value="(v) => setQuery({ to: v })" /></label>
      <label v-if="source === 'openalex'" class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.type') }}<Select :model-value="str('type')" :options="typeOptions" @update:model-value="(v) => setQuery({ type: v })" /></label>
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.sort') }}<Select :model-value="str('sort') || 'relevance'" :options="sortOptions" @update:model-value="(v) => setQuery({ sort: v === 'relevance' ? undefined : v })" /></label>
      <label class="flex h-9 items-center gap-2 text-sm"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="str('oa') === '1'" @change="setQuery({ oa: ($event.target as HTMLInputElement).checked ? '1' : undefined })" />{{ $t('discover.openAccess') }}</label>
      <div class="ml-auto flex items-center gap-3">
        <p v-if="data?.budget" class="text-xs text-muted" data-testid="budget" :title="$t('discover.budgetHint', { time: d(new Date(data.budget.resets_at), 'long') })">
          {{ $t('discover.budget') }}: <span class="font-medium tabular-nums text-fg">{{ budgetText }}</span><span v-if="!data.budget.keyed"> · {{ $t('discover.noKey') }}</span>
        </p>
        <div role="radiogroup" :aria-label="$t('discover.viewLabel')" class="inline-flex rounded-md border border-border p-0.5">
          <button type="button" role="radio" :aria-checked="view === 'list'" :aria-label="$t('discover.viewList')" class="rounded-sm p-1.5 text-muted aria-checked:bg-primary-soft aria-checked:text-primary" @click="setQuery({ view: undefined }, false)"><LayoutList class="size-4" /></button>
          <button type="button" role="radio" :aria-checked="view === 'table'" :aria-label="$t('discover.viewTable')" class="rounded-sm p-1.5 text-muted aria-checked:bg-primary-soft aria-checked:text-primary" @click="setQuery({ view: 'table' }, false)"><Table2 class="size-4" /></button>
        </div>
      </div>
    </div>

    <EmptyState v-if="state === 'idle'" :icon="Search" :title="$t('discover.idleTitle')" :body="source === 'local' ? $t('discover.idleLocal') : $t('discover.idleOpenAlex')" />
    <div v-else-if="state === 'loading'" class="flex flex-col gap-3" aria-busy="true" :aria-label="$t('common.loading')" data-testid="results-loading">
      <div v-for="i in 5" :key="i" class="rounded-lg border border-border bg-surface p-4"><Skeleton class="h-4 w-3/4" /><Skeleton class="mt-2 h-3 w-1/3" /><Skeleton class="mt-3 h-3 w-full" /></div>
    </div>
    <ErrorState v-else-if="state === 'error'" :title="errorTitle" :body="err.message" :request-id="err.rid" data-testid="search-error" @retry="run" />
    <EmptyState v-else-if="data && data.results.length === 0" :icon="SearchX" :title="$t('discover.noResults')" :body="$t('discover.noResultsHint')">
      <Button variant="secondary" @click="setQuery({ source: source === 'local' ? undefined : 'local' })">{{ source === 'local' ? $t('discover.tryOpenAlex') : $t('discover.tryLocal') }}</Button>
    </EmptyState>

    <template v-else-if="data">
      <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
        <label class="flex items-center gap-2 text-sm"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="allSelected" @change="toggleAll" />{{ $t('common.selectAll') }}</label>
        <p class="text-sm text-muted" aria-live="polite" data-testid="result-count">
          {{ $t('discover.resultsOf', { from: (data.page - 1) * data.per_page + 1, to: (data.page - 1) * data.per_page + data.results.length, total: data.total?.toLocaleString('en') ?? '?' }) }}
          <Badge class="ml-1">{{ data.source === 'local' ? $t('discover.scopeLocal') : 'OpenAlex' }}</Badge>
          <Badge v-if="data.cached" class="ml-1" :title="$t('discover.cachedHint')">{{ $t('discover.cached') }}</Badge>
        </p>
        <span class="flex items-center gap-1 text-xs text-muted"><Info class="size-3.5" aria-hidden="true" />{{ data.source === 'local' ? $t('discover.localNote') : $t('discover.providerNote') }}</span>
      </div>

      <div v-if="selected.size" class="flex flex-wrap items-center gap-2 rounded-md border border-primary/40 bg-primary-soft px-3 py-2 text-sm" role="toolbar" :aria-label="$t('common.bulkActions')">
        <span class="font-medium">{{ $t('common.selected', { n: selected.size }) }}</span>
        <Button size="sm" :disabled="bulkBusy" data-testid="bulk-save" @click="saveSelected"><BookmarkPlus />{{ $t('library.saveSelected') }}</Button>
      </div>

      <ul v-if="view === 'list'" class="flex flex-col gap-2" data-testid="results-list">
        <li v-for="p in data.results" :key="p.id" class="flex gap-3 rounded-lg border bg-surface p-4" :class="selected.has(p.id) ? 'border-primary' : 'border-border'">
          <input type="checkbox" class="mt-1 size-4 shrink-0 accent-[var(--primary)]" :checked="selected.has(p.id)" :aria-label="`${$t('common.select')}: ${p.title}`" @change="toggle(p.id)" />
          <div class="min-w-0 flex-1">
            <RouterLink :to="`/app/papers/${p.id}`" class="font-medium leading-snug hover:text-primary">{{ p.title }}</RouterLink>
            <p class="mt-0.5 text-xs text-muted">
              {{ authorLine(p) || $t('common.unknown') }} · {{ p.year ?? $t('common.unknown') }} · <span :class="!p.venue && 'italic'">{{ p.venue ?? (p.arxiv_id ? 'arXiv' : $t('paper.venueUnknown')) }}</span>
              <template v-if="p.cited_by_count !== null"> · {{ $t('paper.citations', { n: p.cited_by_count.toLocaleString('en') }) }}</template>
            </p>
            <p class="mt-2 line-clamp-2 text-sm text-muted" :class="!p.abstract && 'italic'">{{ p.abstract ?? $t('discover.noAbstract') }}</p>
            <div class="mt-2 flex flex-wrap items-center gap-1.5">
              <Badge v-if="p.type" tone="primary">{{ p.type }}</Badge>
              <Badge v-if="p.is_oa" tone="success">{{ $t('paper.openAccess') }}</Badge>
              <Badge v-if="p.missing.length">{{ $t('discover.missing', { fields: missingLabel(p.missing) }) }}</Badge>
            </div>
          </div>
          <div class="flex shrink-0 flex-col items-end gap-1">
            <SaveToLibrary :paper-id="p.id" :library-item-id="p.library_item_id" @saved="(id) => markSaved(p.id, id)" />
            <Button variant="ghost" size="sm" :aria-label="`${$t('discover.preview')}: ${p.title}`" @click="preview(p)"><Eye /><span class="hidden sm:inline">{{ $t('discover.preview') }}</span></Button>
          </div>
        </li>
      </ul>

      <div v-else class="overflow-x-auto rounded-lg border border-border bg-surface" data-testid="results-table">
        <table class="w-full min-w-[820px] text-sm">
          <thead class="sticky top-0 bg-surface-muted text-left text-xs font-medium text-muted">
            <tr>
              <th class="w-10 px-3 py-2"><span class="sr-only">{{ $t('common.select') }}</span></th>
              <th class="px-3 py-2">{{ $t('common.title') }}</th>
              <th class="px-3 py-2">{{ $t('common.authors') }}</th>
              <th class="px-3 py-2">{{ $t('common.year') }}</th>
              <th class="px-3 py-2">{{ $t('paper.venue') }}</th>
              <th class="px-3 py-2 text-right">{{ $t('paper.citedBy') }}</th>
              <th class="px-3 py-2">DOI</th>
              <th class="px-3 py-2"><span class="sr-only">{{ $t('common.more') }}</span></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="p in data.results" :key="p.id" class="hover:bg-surface-muted/60">
              <td class="px-3 py-2"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="selected.has(p.id)" :aria-label="`${$t('common.select')}: ${p.title}`" @change="toggle(p.id)" /></td>
              <td class="max-w-sm px-3 py-2"><RouterLink :to="`/app/papers/${p.id}`" class="line-clamp-2 font-medium hover:text-primary">{{ p.title }}</RouterLink></td>
              <td class="px-3 py-2 text-muted">{{ authorLine(p, 2) }}</td>
              <td class="px-3 py-2 tabular-nums">{{ p.year ?? '—' }}</td>
              <td class="max-w-[12rem] truncate px-3 py-2 text-muted" :class="!p.venue && 'italic'">{{ p.venue ?? $t('common.unknown') }}</td>
              <td class="px-3 py-2 text-right tabular-nums" :class="p.cited_by_count === null && 'italic text-muted'">{{ p.cited_by_count ?? $t('common.unknown') }}</td>
              <td class="max-w-[12rem] truncate px-3 py-2 text-muted" :class="!p.doi && 'italic'">{{ p.doi ?? $t('common.unknown') }}</td>
              <td class="px-3 py-2"><div class="flex items-center gap-1"><SaveToLibrary :paper-id="p.id" :library-item-id="p.library_item_id" @saved="(id) => markSaved(p.id, id)" /><Button variant="ghost" size="icon-sm" :aria-label="`${$t('discover.preview')}: ${p.title}`" @click="preview(p)"><Eye /></Button></div></td>
            </tr>
          </tbody>
        </table>
      </div>

      <nav v-if="totalPages > 1" class="flex items-center justify-center gap-2" :aria-label="$t('discover.pagination')">
        <Button variant="secondary" size="sm" :disabled="page <= 1" @click="setQuery({ page: page - 1 > 1 ? String(page - 1) : undefined }, false)"><ChevronLeft />{{ $t('discover.prev') }}</Button>
        <span class="text-sm tabular-nums text-muted">{{ $t('discover.pageOf', { n: page, total: totalPages.toLocaleString('en') }) }}</span>
        <Button variant="secondary" size="sm" :disabled="page >= totalPages" data-testid="next-page" @click="setQuery({ page: String(page + 1) }, false)">{{ $t('discover.next') }}<ChevronRight /></Button>
      </nav>
    </template>

    <PaperPreview v-model:open="previewOpen" :paper="previewPaper" @saved="(id) => previewPaper && markSaved(previewPaper.id, id)" />
  </div>
</template>
