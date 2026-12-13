<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookmarkPlus, Info, LayoutList, Search, SearchX, Table2, Eye, AlertCircle } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Select from '@/components/ui/Select.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import PaperPreview from './PaperPreview.vue'
import PrototypeBadgeInline from '@/components/ui/PrototypeBadge.vue'
import { missingFields, papers, type Paper } from '@/lib/prototype'
import { shortAuthors } from '@/lib/utils'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

defineOptions({ name: 'DiscoverPage' })
const { t } = useI18n()
const route = useRoute()
const router = useRouter()

// All filters live in the URL so deep links and back navigation restore them.
const q = ref(String(route.query.q ?? 'retrieval'))
const scope = computed({ get: () => String(route.query.scope ?? 'openalex'), set: (v) => setQuery({ scope: v }) })
const sort = computed({ get: () => String(route.query.sort ?? 'relevance'), set: (v) => setQuery({ sort: v }) })
const view = computed({ get: () => String(route.query.view ?? 'list'), set: (v) => setQuery({ view: v }) })
const yearFrom = computed({ get: () => String(route.query.from ?? ''), set: (v) => setQuery({ from: v || undefined }) })
const oaOnly = computed({ get: () => route.query.oa === '1', set: (v) => setQuery({ oa: v ? '1' : undefined }) })
const demoState = computed(() => String(route.query.state ?? 'ok')) // prototype: loading | empty | error | partial

function setQuery(patch: Record<string, string | undefined>) {
  router.replace({ query: { ...route.query, ...patch } })
}
function submit() { setQuery({ q: q.value || undefined, state: undefined }) }
watch(() => route.query.q, (v) => (q.value = String(v ?? '')))

const results = computed<Paper[]>(() => {
  const term = String(route.query.q ?? 'retrieval').toLowerCase().trim()
  let r = papers.filter((p) => !term || (p.title + ' ' + (p.abstract ?? '')).toLowerCase().includes(term))
  if (yearFrom.value) r = r.filter((p) => p.year >= Number(yearFrom.value))
  if (sort.value === 'date') r = [...r].sort((a, b) => b.published.localeCompare(a.published))
  return r
})

const selected = ref<Set<string>>(new Set())
const allSelected = computed(() => results.value.length > 0 && results.value.every((p) => selected.value.has(p.id)))
function toggle(id: string) { const s = new Set(selected.value); if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s }
function toggleAll() { selected.value = allSelected.value ? new Set() : new Set(results.value.map((p) => p.id)) }
function saveSelected() { toast(t('common.saved') + `: ${selected.value.size} (prototype, not persisted)`, 'success'); selected.value = new Set() }

const previewOpen = ref(false)
const previewPaper = ref<Paper | null>(null)
function preview(p: Paper) { previewPaper.value = p; previewOpen.value = true }

const scopeOptions = computed(() => [{ value: 'openalex', label: t('discover.scopeProvider') }, { value: 'local', label: t('discover.scopeLocal') }])
const sortOptions = computed(() => [{ value: 'relevance', label: t('discover.sortRelevance') }, { value: 'date', label: t('discover.sortDate') }, { value: 'citations', label: t('discover.sortCitations') }])
const yearOptions = [{ value: '', label: 'Any year' }, { value: '2026', label: '2026+' }, { value: '2024', label: '2024+' }, { value: '2020', label: '2020+' }]
</script>

<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('discover.title')" />

    <form role="search" class="flex flex-col gap-2 sm:flex-row" @submit.prevent="submit">
      <label for="dq" class="sr-only">{{ $t('discover.placeholder') }}</label>
      <input id="dq" v-model="q" class="h-10 flex-1 rounded-md border border-border-strong bg-surface px-3 text-[15px] placeholder:text-muted" :placeholder="$t('discover.placeholder')" />
      <Button type="submit" class="h-10"><Search />{{ $t('discover.submit') }}</Button>
    </form>

    <div class="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-surface p-3" role="group" :aria-label="$t('discover.filters')">
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.scope') }}<Select v-model="scope" :options="scopeOptions" /></label>
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.yearFrom') }}<Select v-model="yearFrom" :options="yearOptions" /></label>
      <label class="flex flex-col gap-1 text-xs font-medium text-muted">{{ $t('discover.sort') }}<Select v-model="sort" :options="sortOptions" /></label>
      <label class="flex h-9 items-center gap-2 text-sm"><input v-model="oaOnly" type="checkbox" class="size-4 accent-[var(--primary)]" />{{ $t('discover.openAccess') }}</label>
      <div class="ml-auto flex items-center gap-3">
        <div class="hidden text-xs text-muted lg:block">
          {{ $t('discover.budget') }}: <span class="font-medium tabular-nums text-fg">$0.04 / $1.00</span>
        </div>
        <div role="radiogroup" :aria-label="$t('discover.viewList')" class="inline-flex rounded-md border border-border p-0.5">
          <button type="button" role="radio" :aria-checked="view === 'list'" :aria-label="$t('discover.viewList')" class="rounded-sm p-1.5 text-muted aria-checked:bg-primary-soft aria-checked:text-primary" @click="view = 'list'"><LayoutList class="size-4" /></button>
          <button type="button" role="radio" :aria-checked="view === 'table'" :aria-label="$t('discover.viewTable')" class="rounded-sm p-1.5 text-muted aria-checked:bg-primary-soft aria-checked:text-primary" @click="view = 'table'"><Table2 class="size-4" /></button>
        </div>
      </div>
    </div>

    <!-- States -->
    <div v-if="demoState === 'loading'" class="flex flex-col gap-3" aria-busy="true" :aria-label="$t('common.loading')">
      <div v-for="i in 5" :key="i" class="rounded-lg border border-border bg-surface p-4"><Skeleton class="h-4 w-3/4" /><Skeleton class="mt-2 h-3 w-1/3" /><Skeleton class="mt-3 h-3 w-full" /></div>
    </div>
    <ErrorState v-else-if="demoState === 'error'" :title="$t('discover.error')" :body="$t('discover.errorHint')" request-id="req_7f3a9c21" @retry="setQuery({ state: undefined })" />
    <EmptyState v-else-if="demoState === 'empty' || results.length === 0" :icon="SearchX" :title="$t('discover.noResults')" :body="$t('discover.noResultsHint')">
      <Button variant="secondary" @click="scope = scope === 'local' ? 'openalex' : 'local'">{{ scope === 'local' ? $t('discover.scopeProvider') : $t('discover.scopeLocal') }}</Button>
    </EmptyState>

    <template v-else>
      <div v-if="demoState === 'partial'" role="status" class="flex items-center gap-2 rounded-md border border-warning/30 bg-warning-soft px-3 py-2 text-sm"><AlertCircle class="size-4 text-warning" aria-hidden="true" />{{ $t('discover.partial') }}</div>

      <div class="flex flex-wrap items-center gap-3">
        <label class="flex items-center gap-2 text-sm"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="allSelected" @change="toggleAll" />{{ $t('common.selectAll') }}</label>
        <p class="text-sm text-muted" aria-live="polite">{{ $t('discover.results', { n: results.length }) }} · <Badge>{{ scope === 'local' ? $t('discover.scopeLocal') : 'OpenAlex' }}</Badge> · <PrototypeBadgeInline /></p>
        <span class="flex items-center gap-1 text-xs text-muted"><Info class="size-3.5" aria-hidden="true" />{{ $t('discover.providerNote') }}</span>
        <Button v-if="selected.size" size="sm" class="ml-auto" @click="saveSelected"><BookmarkPlus />{{ $t('discover.saveSelected', { n: selected.size }) }}</Button>
      </div>

      <ul v-if="view === 'list'" class="flex flex-col gap-2" data-testid="results-list">
        <li v-for="p in results" :key="p.id" class="flex gap-3 rounded-lg border border-border bg-surface p-4" :class="selected.has(p.id) && 'border-primary'">
          <input type="checkbox" class="mt-1 size-4 shrink-0 accent-[var(--primary)]" :checked="selected.has(p.id)" :aria-label="`${$t('common.select')}: ${p.title}`" @change="toggle(p.id)" />
          <div class="min-w-0 flex-1">
            <RouterLink :to="`/app/papers/${p.id}`" class="font-medium leading-snug hover:text-primary">{{ p.title }}</RouterLink>
            <p class="mt-0.5 text-xs text-muted">{{ shortAuthors(p.authors) }} · {{ p.year }} · arXiv preprint</p>
            <p class="mt-2 line-clamp-2 text-sm text-muted">{{ p.abstract ?? $t('discover.noAbstract') }}</p>
            <div class="mt-2 flex flex-wrap items-center gap-1.5">
              <Badge tone="primary">{{ p.primaryCategory }}</Badge>
              <Badge tone="success">Open access</Badge>
              <Badge v-if="missingFields(p).length" :title="$t('discover.missing', { fields: missingFields(p).join(', ') })">{{ $t('discover.missing', { fields: missingFields(p).join(', ') }) }}</Badge>
            </div>
          </div>
          <div class="flex shrink-0 flex-col gap-1">
            <Button variant="ghost" size="sm" @click="preview(p)"><Eye />{{ $t('discover.preview') }}</Button>
          </div>
        </li>
      </ul>

      <div v-else class="overflow-x-auto rounded-lg border border-border bg-surface" data-testid="results-table">
        <table class="w-full min-w-[720px] text-sm">
          <thead class="sticky top-0 bg-surface-muted text-left text-xs font-medium text-muted">
            <tr>
              <th class="w-10 px-3 py-2"><span class="sr-only">{{ $t('common.select') }}</span></th>
              <th class="sticky left-0 bg-surface-muted px-3 py-2">{{ $t('common.title') }}</th>
              <th class="px-3 py-2">{{ $t('common.authors') }}</th>
              <th class="px-3 py-2">{{ $t('common.year') }}</th>
              <th class="px-3 py-2">DOI</th>
              <th class="px-3 py-2"><span class="sr-only">{{ $t('common.more') }}</span></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="p in results" :key="p.id" class="hover:bg-surface-muted/60">
              <td class="px-3 py-2"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="selected.has(p.id)" :aria-label="`${$t('common.select')}: ${p.title}`" @change="toggle(p.id)" /></td>
              <td class="sticky left-0 max-w-md bg-surface px-3 py-2"><RouterLink :to="`/app/papers/${p.id}`" class="line-clamp-2 font-medium hover:text-primary">{{ p.title }}</RouterLink></td>
              <td class="px-3 py-2 text-muted">{{ shortAuthors(p.authors, 2) }}</td>
              <td class="px-3 py-2 tabular-nums">{{ p.year }}</td>
              <td class="px-3 py-2 text-muted italic">{{ p.doi ?? $t('common.unknown') }}</td>
              <td class="px-3 py-2"><Button variant="ghost" size="icon-sm" :aria-label="`${$t('discover.preview')}: ${p.title}`" @click="preview(p)"><Eye /></Button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <PaperPreview v-model:open="previewOpen" :paper="previewPaper" />
  </div>
</template>

