<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { BookmarkPlus, Check, Network, Search, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { ApiError } from '@/lib/api/client'
import { listItems, savePaper, type LibraryItem } from '@/lib/library'
import {
  buildGraph, deleteGraph, filterGraph, getGraph, layout, listGraphs, saveGraph,
  type Direction, type GraphEdge, type GraphNode, type Relation, type SavedGraphSummary,
} from '@/lib/graphs'
import { useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'
import { toast } from '@/lib/toast'

const { t, d } = useI18n()
const route = useRoute()
const router = useRouter()
const ws = useWorkspaceStore()
const projects = useProjectsStore()

const q = ref('')
const items = ref<LibraryItem[]>([])
const seedId = ref<string>(typeof route.query.seed === 'string' ? route.query.seed : '')
const seedTitle = ref('')
const direction = ref<Direction>('both')
const limit = ref(30)
const busy = ref(false)
const error = ref('')
const graph = ref<{ nodes: GraphNode[]; edges: GraphEdge[]; seed: string; provenance?: { retrieved_at: string; cached: boolean; cost_usd: number; references_total: number | null; citations_total: number | null }; truncated?: { references: boolean; citations: boolean } } | null>(null)
const savedTitle = ref('')
const selected = ref<string | null>(null)
const filter = ref({ yearFrom: '' as string | number, yearTo: '' as string | number, minCitations: 0, relations: ['reference', 'citation'] as Relation[], onlyLibrary: false })
const saved = ref<SavedGraphSummary[]>([])
const saveTitle = ref('')

async function searchSeeds() {
  try { items.value = (await listItems({ q: q.value.trim() || undefined, per_page: 10, project: ws.projectId ?? undefined })).results } catch { items.value = [] }
}
let timer: ReturnType<typeof setTimeout> | undefined
watch(q, () => { clearTimeout(timer); timer = setTimeout(searchSeeds, 250) })
watch(() => ws.projectId, () => { void searchSeeds(); void loadSaved() }, { immediate: true })
async function loadSaved() { try { saved.value = await listGraphs(ws.projectId ?? undefined) } catch { saved.value = [] } }

function pick(i: LibraryItem) { seedId.value = i.id; seedTitle.value = i.paper.title; void router.replace({ query: { ...route.query, seed: i.id } }) }
async function build() {
  if (!seedId.value) return
  busy.value = true
  error.value = ''
  try {
    const g = await buildGraph({ seed_item_id: seedId.value, direction: direction.value, limit: limit.value })
    graph.value = g
    savedTitle.value = ''
    selected.value = g.seed
    saveTitle.value = `${t('explore.citationsOf')} ${g.nodes.find((n) => n.relation === 'seed')?.title.slice(0, 80) ?? ''}`
  } catch (e) {
    error.value = e instanceof ApiError ? (Object.values(e.body.fields).flat()[0] ?? e.body.message) : String(e)
  } finally { busy.value = false }
}
async function openSaved(s: SavedGraphSummary) {
  try {
    const g = await getGraph(s.id)
    const seed = g.nodes.find((n) => n.relation === 'seed')
    graph.value = { nodes: g.nodes, edges: g.edges, seed: seed?.paper_id ?? '' }
    savedTitle.value = g.title
    selected.value = seed?.paper_id ?? null
  } catch (e) { toast(String(e), 'error') }
}
async function removeSaved(s: SavedGraphSummary) {
  try { await deleteGraph(s.id); saved.value = saved.value.filter((x) => x.id !== s.id) } catch (e) { toast(String(e), 'error') }
}

const num = (v: string | number) => (v === '' || v === null ? null : Number(v))
const view = computed(() => graph.value ? filterGraph(graph.value.nodes, graph.value.edges, { yearFrom: num(filter.value.yearFrom), yearTo: num(filter.value.yearTo), minCitations: Number(filter.value.minCitations) || 0, relations: filter.value.relations, onlyLibrary: filter.value.onlyLibrary }) : null)
const placed = computed(() => (view.value ? layout(view.value.nodes, 800, 560) : []))
const pos = computed(() => new Map(placed.value.map((p) => [p.node.paper_id, p])))
const sel = computed(() => graph.value?.nodes.find((n) => n.paper_id === selected.value) ?? null)
const selEdges = computed(() => {
  if (!view.value || !selected.value) return { cites: 0, citedBy: 0 }
  return { cites: view.value.edges.filter((e) => e.source === selected.value).length, citedBy: view.value.edges.filter((e) => e.target === selected.value).length }
})
const rows = computed(() => (view.value?.nodes ?? []).slice().sort((a, b) => (a.relation === 'seed' ? -1 : b.relation === 'seed' ? 1 : (b.cited_by_count ?? 0) - (a.cited_by_count ?? 0))))

async function addToLibrary(n: GraphNode) {
  try {
    const it = await savePaper({ paper_id: n.paper_id, project_id: ws.projectId })
    for (const x of graph.value!.nodes) if (x.paper_id === n.paper_id) x.library_item_id = it.id
    toast(t('explore.saved'))
  } catch (e) { toast(String(e), 'error') }
}
async function save() {
  if (!graph.value || !view.value || !ws.projectId) return
  try {
    const g = await saveGraph(ws.projectId, { title: saveTitle.value.trim() || 'Graph', seed_item_id: seedId.value, direction: direction.value, limit: limit.value, nodes: view.value.nodes.map((n) => ({ paper_id: n.paper_id, relation: n.relation })) })
    saved.value = [g, ...saved.value]
    toast(t('explore.graphSaved'))
  } catch (e) { toast(e instanceof ApiError ? e.body.message : String(e), 'error') }
}
const color = { seed: 'var(--primary)', reference: 'var(--success)', citation: 'var(--warning)' } as const
const byline = (n: GraphNode) => [n.authors[0] ? n.authors[0] + (n.authors_total > 1 ? ' et al.' : '') : '', n.year].filter(Boolean).join(' · ')
function toggleRel(r: Relation) { filter.value.relations = filter.value.relations.includes(r) ? filter.value.relations.filter((x) => x !== r) : [...filter.value.relations, r] }
void projects.refresh()
</script>

<template>
  <div class="mx-auto flex max-w-7xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('explore.title')" :subtitle="$t('explore.subtitle')" :prototype="false" />

    <section class="grid gap-4 rounded-lg border border-border bg-surface p-4 lg:grid-cols-[1fr_auto]" :aria-label="$t('explore.seedSection')">
      <div class="min-w-0">
        <label class="relative block"><span class="text-sm font-medium">{{ $t('explore.seed') }}</span>
          <Search class="pointer-events-none absolute bottom-2.5 left-2.5 size-4 text-muted" aria-hidden="true" />
          <Input v-model="q" type="search" class="mt-1 pl-8" :placeholder="$t('explore.seedSearch')" />
        </label>
        <ul class="mt-2 flex max-h-44 flex-col overflow-y-auto" :aria-label="$t('explore.seedOptions')">
          <li v-for="i in items" :key="i.id">
            <button type="button" class="flex w-full items-start gap-2 rounded px-2 py-1.5 text-left text-sm hover:bg-surface-muted" :aria-pressed="seedId === i.id" :class="seedId === i.id && 'bg-primary-soft'" @click="pick(i)">
              <Check class="mt-0.5 size-4 shrink-0" :class="seedId === i.id ? 'text-primary' : 'invisible'" aria-hidden="true" />
              <span class="min-w-0"><span class="line-clamp-1 font-medium">{{ i.paper.title }}</span><span class="text-xs text-muted">{{ i.paper.year }}</span></span>
            </button>
          </li>
          <li v-if="!items.length" class="px-2 py-1.5 text-sm text-muted">{{ $t('explore.noSeeds') }}</li>
        </ul>
      </div>
      <div class="flex flex-wrap items-end gap-3 lg:w-72 lg:flex-col lg:items-stretch">
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('explore.direction') }}<Select v-model="direction" :options="(['both', 'references', 'citations'] as const).map((v) => ({ value: v, label: $t(`explore.dir_${v}`) }))" /></label>
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('explore.limit') }}<Select :model-value="String(limit)" :options="['10', '20', '30', '50'].map((v) => ({ value: v, label: v }))" @update:model-value="(v) => (limit = Number(v))" /></label>
        <Button :disabled="!seedId || busy" data-testid="build-graph" @click="build"><Network />{{ busy ? $t('common.loading') : $t('explore.build') }}</Button>
        <p class="text-xs text-muted">{{ $t('explore.costNote') }}</p>
      </div>
    </section>
    <p v-if="error" class="rounded-md border border-error/40 bg-error-soft p-3 text-sm text-error" role="alert">{{ error }}</p>

    <section v-if="saved.length" :aria-label="$t('explore.savedGraphs')">
      <p class="pb-1 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('explore.savedGraphs') }}</p>
      <ul class="flex flex-wrap gap-2">
        <li v-for="s in saved" :key="s.id" class="flex items-center gap-1 rounded-md border border-border bg-surface pl-3 text-sm">
          <button type="button" class="py-1.5 hover:text-primary" @click="openSaved(s)">{{ s.title }} <span class="text-xs text-muted">· {{ s.node_count }} · {{ d(new Date(s.created_at), 'short') }}</span></button>
          <Button variant="ghost" size="icon-sm" :aria-label="$t('explore.deleteGraph', { title: s.title })" @click="removeSaved(s)"><Trash2 /></Button>
        </li>
      </ul>
    </section>

    <EmptyState v-if="!graph" :icon="Network" :title="$t('explore.emptyTitle')" :body="$t('explore.emptyBody')" />
    <template v-else>
      <div class="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-surface p-3 text-sm" role="group" :aria-label="$t('explore.filters')">
        <div class="flex gap-1" role="group" :aria-label="$t('explore.show')">
          <button v-for="r in (['reference', 'citation'] as const)" :key="r" type="button" :aria-pressed="filter.relations.includes(r)" class="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5" :class="filter.relations.includes(r) ? 'border-border-strong bg-surface-muted' : 'border-border text-muted line-through'" @click="toggleRel(r)">
            <span class="size-2.5 rounded-full" :style="{ background: color[r] }" aria-hidden="true" />{{ $t(`explore.rel_${r}`) }}
          </button>
        </div>
        <label class="flex flex-col gap-1">{{ $t('explore.yearFrom') }}<Input v-model="filter.yearFrom" inputmode="numeric" class="h-8 w-24" /></label>
        <label class="flex flex-col gap-1">{{ $t('explore.yearTo') }}<Input v-model="filter.yearTo" inputmode="numeric" class="h-8 w-24" /></label>
        <label class="flex flex-col gap-1">{{ $t('explore.minCitations') }}<Input v-model="filter.minCitations" inputmode="numeric" class="h-8 w-24" /></label>
        <label class="flex items-center gap-2 pb-1.5"><input v-model="filter.onlyLibrary" type="checkbox" class="size-4 accent-[var(--primary)]" />{{ $t('explore.onlyLibrary') }}</label>
        <span class="flex-1" />
        <form v-if="!savedTitle" class="flex items-end gap-2" @submit.prevent="save">
          <label class="flex flex-col gap-1">{{ $t('explore.graphName') }}<Input v-model="saveTitle" maxlength="200" class="h-8 w-56" /></label>
          <Button type="submit" size="sm" :disabled="!ws.projectId" :title="!ws.projectId ? $t('explore.needProject') : undefined">{{ $t('explore.saveGraph') }}</Button>
        </form>
        <Badge v-else tone="primary">{{ $t('explore.savedSnapshot', { title: savedTitle }) }}</Badge>
      </div>

      <TabsRoot default-value="map" class="flex flex-col gap-3">
        <TabsList class="flex gap-4 border-b border-border">
          <TabsTrigger v-for="tb in ['map', 'list']" :key="tb" :value="tb" class="-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary">{{ $t(`explore.tab_${tb}`) }} ({{ view?.nodes.length ?? 0 }})</TabsTrigger>
        </TabsList>
        <TabsContent value="map">
          <div class="grid gap-4 lg:grid-cols-[1fr_20rem]">
            <figure class="rounded-lg border border-border bg-surface p-2">
              <svg viewBox="0 0 800 560" class="h-auto w-full" role="group" :aria-label="$t('explore.mapLabel', { n: view?.nodes.length ?? 0, e: view?.edges.length ?? 0 })" data-testid="graph-map">
                <g stroke="var(--text-muted)" stroke-opacity="0.25">
                  <line v-for="(e, i) in view?.edges ?? []" :key="i" :x1="pos.get(e.source)?.x" :y1="pos.get(e.source)?.y" :x2="pos.get(e.target)?.x" :y2="pos.get(e.target)?.y" :stroke-opacity="selected && (e.source === selected || e.target === selected) ? 0.9 : 0.25" :stroke="selected && (e.source === selected || e.target === selected) ? 'var(--primary)' : undefined" stroke-width="1" />
                </g>
                <g v-for="p in placed" :key="p.node.paper_id" role="button" tabindex="0" :aria-label="`${p.node.title}, ${$t('explore.rel_' + p.node.relation)}, ${p.node.year ?? ''}`" class="cursor-pointer focus:outline-none" @click="selected = p.node.paper_id" @keydown.enter.space.prevent="selected = p.node.paper_id">
                  <circle :cx="p.x" :cy="p.y" :r="p.r" :fill="p.node.library_item_id ? color[p.node.relation] : 'var(--surface)'" :stroke="color[p.node.relation]" :stroke-width="selected === p.node.paper_id ? 4 : 2" />
                  <title>{{ p.node.title }} ({{ p.node.year ?? '?' }}) · {{ p.node.cited_by_count ?? '?' }} {{ $t('explore.citationsShort') }}</title>
                </g>
              </svg>
              <figcaption class="flex flex-wrap gap-x-4 gap-y-1 px-2 pb-1 text-xs text-muted">
                <span>{{ $t('explore.legendLeft') }}</span><span>{{ $t('explore.legendRight') }}</span><span>{{ $t('explore.legendFill') }}</span><span>{{ $t('explore.legendSize') }}</span>
              </figcaption>
            </figure>
            <aside v-if="sel" class="rounded-lg border border-border bg-surface p-4 text-sm" :aria-label="$t('explore.details')">
              <Badge :tone="sel.relation === 'seed' ? 'primary' : sel.relation === 'reference' ? 'success' : 'warning'">{{ $t(`explore.rel_${sel.relation}`) }}</Badge>
              <p class="mt-2 font-medium">{{ sel.title }}</p>
              <p class="mt-1 text-xs text-muted">{{ byline(sel) }}<template v-if="sel.venue"> · {{ sel.venue }}</template></p>
              <p class="mt-2 text-xs">{{ $t('explore.citedBy', { n: sel.cited_by_count ?? '?' }) }}</p>
              <p class="mt-1 text-xs text-muted">{{ $t('explore.edgesHere', { out: selEdges.cites, in: selEdges.citedBy }) }}</p>
              <div class="mt-3 flex flex-wrap gap-2">
                <Button v-if="!sel.library_item_id" size="sm" @click="addToLibrary(sel)"><BookmarkPlus />{{ $t('explore.saveToLibrary') }}</Button>
                <Badge v-else tone="success">{{ $t('explore.inLibrary') }}</Badge>
                <Button as="RouterLink" :to="`/app/papers/${sel.paper_id}`" size="sm" variant="ghost">{{ $t('explore.details') }}</Button>
              </div>
            </aside>
          </div>
        </TabsContent>
        <TabsContent value="list">
          <div class="overflow-x-auto rounded-lg border border-border bg-surface">
            <table class="w-full min-w-[720px] text-sm" data-testid="graph-list">
              <thead class="bg-surface-muted text-left text-xs text-muted"><tr><th class="px-3 py-2">{{ $t('reviews.paper') }}</th><th class="px-3 py-2">{{ $t('explore.relation') }}</th><th class="px-3 py-2">{{ $t('common.year') }}</th><th class="px-3 py-2">{{ $t('explore.citationsCol') }}</th><th class="px-3 py-2">{{ $t('explore.library') }}</th></tr></thead>
              <tbody class="divide-y divide-border">
                <tr v-for="n in rows" :key="n.paper_id">
                  <td class="max-w-md px-3 py-2"><span class="line-clamp-2 font-medium">{{ n.title }}</span><span class="text-xs text-muted">{{ byline(n) }}</span></td>
                  <td class="px-3 py-2"><Badge :tone="n.relation === 'seed' ? 'primary' : n.relation === 'reference' ? 'success' : 'warning'">{{ $t(`explore.rel_${n.relation}`) }}</Badge></td>
                  <td class="px-3 py-2 tabular-nums">{{ n.year ?? $t('common.unknown') }}</td>
                  <td class="px-3 py-2 tabular-nums">{{ n.cited_by_count ?? $t('common.unknown') }}</td>
                  <td class="px-3 py-2"><Badge v-if="n.library_item_id" tone="success">{{ $t('explore.inLibrary') }}</Badge><Button v-else size="sm" variant="secondary" @click="addToLibrary(n)">{{ $t('explore.saveToLibrary') }}</Button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </TabsContent>
      </TabsRoot>
      <p v-if="graph.provenance" class="text-xs text-muted">
        {{ $t('explore.provenance', { when: d(new Date(graph.provenance.retrieved_at), 'long'), cost: graph.provenance.cost_usd.toFixed(4) }) }}
        <template v-if="graph.provenance.cached"> {{ $t('explore.cached') }}</template>
        <template v-if="graph.truncated?.references"> {{ $t('explore.truncRefs', { shown: limit, total: graph.provenance.references_total }) }}</template>
        <template v-if="graph.truncated?.citations"> {{ $t('explore.truncCites', { shown: limit, total: graph.provenance.citations_total }) }}</template>
      </p>
      <p v-else class="text-xs text-muted">{{ $t('explore.snapshotNote') }}</p>
    </template>
  </div>
</template>
