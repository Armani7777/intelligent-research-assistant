<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import * as pdfjs from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { ArrowLeft, ChevronLeft, ChevronRight, FileSearch, Highlighter, Minus, PanelRight, Plus, RotateCw, Search, Maximize2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Drawer from '@/components/ui/Drawer.vue'
import ItemNotes from '@/features/notes/ItemNotes.vue'
import PdfViewer, { type Selection } from './PdfViewer.vue'
import FileStatus from './FileStatus.vue'
import HighlightCard from './HighlightCard.vue'
import { contentUrl, createHighlight, getFile, listHighlights, PENDING, reparseFile, searchFile, type FileSearchHit, type Highlight, type PaperFile } from '@/lib/files'
import { getItem, type LibraryItem } from '@/lib/library'
import { UUID_RX } from '@/lib/papers'
import { ApiError } from '@/lib/api/client'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const fileId = computed(() => String(route.params.assetId))

const file = ref<PaperFile | null>(null)
const item = ref<LibraryItem | null>(null)
const doc = shallowRef<pdfjs.PDFDocumentProxy | null>(null)
const state = ref<'loading' | 'ok' | 'notfound' | 'error'>('loading')
const err = ref({ message: '', rid: '' })
const highlights = ref<Highlight[]>([])
const viewer = ref<InstanceType<typeof PdfViewer> | null>(null)
let poll: ReturnType<typeof setTimeout> | undefined
const scale = ref(1.25)
let loading: pdfjs.PDFDocumentLoadingTask | null = null

async function refreshFile() {
  clearTimeout(poll)
  file.value = await getFile(fileId.value)
  if (PENDING.includes(file.value.status)) poll = setTimeout(() => void refreshFile().catch(() => {}), 1500)
}
async function load() {
  state.value = 'loading'
  void loading?.destroy()
  doc.value = null
  if (!UUID_RX.test(fileId.value)) { state.value = 'notfound'; return }
  try {
    await refreshFile()
    ;[item.value, highlights.value] = await Promise.all([getItem(file.value!.library_item_id), listHighlights(fileId.value)])
    loading = pdfjs.getDocument({ url: contentUrl(fileId.value), withCredentials: true })
    doc.value = await loading.promise
    state.value = 'ok'
    // Narrow screens start at fit-to-width instead of a fixed zoom.
    const first = (await doc.value.getPage(1)).getViewport({ scale: 1 })
    if (window.innerWidth < 1024 && first.width * scale.value > window.innerWidth - 32) await fitWidth()
    const p = Number(route.query.page)
    if (p > 1) setTimeout(() => viewer.value?.scrollToPage(p), 300)
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) { state.value = 'notfound'; return }
    err.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: e instanceof Error ? e.message : String(e), rid: '' }
    state.value = 'error'
  }
}
watch(fileId, load, { immediate: true })
onBeforeUnmount(() => { clearTimeout(poll); void loading?.destroy() })

// ---- navigation & zoom
const page = ref(1)
const pageInput = ref('1')
watch(page, (p) => { pageInput.value = String(p); router.replace({ query: { ...route.query, page: p > 1 ? String(p) : undefined } }) })
const total = computed(() => doc.value?.numPages ?? 0)
function go(n: number) { const p = Math.min(Math.max(1, n), total.value || 1); viewer.value?.scrollToPage(p); page.value = p }
const zoomPct = computed(() => Math.round(scale.value * 100))
const zoom = (d: number) => (scale.value = Math.min(3, Math.max(0.5, Math.round((scale.value + d) * 100) / 100)))
async function fitWidth() {
  if (!doc.value) return
  const vp = (await doc.value.getPage(page.value)).getViewport({ scale: 1 })
  const w = (document.querySelector('[data-testid="pdf-scroller"]') as HTMLElement | null)?.clientWidth ?? window.innerWidth
  scale.value = Math.max(0.5, Math.min(3, Math.floor(((w - 48) / vp.width) * 100) / 100))
}

// ---- find (server-side over extracted text)
const q = ref('')
const term = ref('')
const hits = ref<FileSearchHit[] | null>(null)
const hitsTotal = ref(0)
async function find() {
  term.value = q.value.trim()
  if (!term.value) { hits.value = null; return }
  sideTab.value = 'search'
  sideOpen.value = true
  try { const r = await searchFile(fileId.value, term.value); hits.value = r.results; hitsTotal.value = r.total; if (r.results[0]) go(r.results[0].page) } catch (e) { toast(String(e), 'error') }
}

// ---- highlights
const selection = ref<Selection | null>(null)
const activeHighlight = ref<string | null>(null)
async function addHighlight() {
  const s = selection.value
  if (!s) return
  try {
    const h = await createHighlight(fileId.value, { page: s.page, rects: s.rects, quote: s.quote })
    highlights.value = [...highlights.value, h].sort((a, b) => a.page - b.page || a.rects[0]![1]! - b.rects[0]![1]!)
    activeHighlight.value = h.id
    window.getSelection()?.removeAllRanges()
    selection.value = null
    sideTab.value = 'highlights'
    toast(t('reader.highlightSaved'), 'success')
  } catch (e) { toast(e instanceof ApiError ? e.body.message : String(e), 'error') }
}
function gotoHighlight(h: Highlight) { activeHighlight.value = h.id; viewer.value?.scrollToPage(h.page, Math.max(0, h.rects[0]![1]! - 0.1)); page.value = h.page }
async function retry() {
  if (!file.value) return
  try { file.value = await reparseFile(file.value.id); void refreshFile() } catch (e) { toast(String(e), 'error') }
}

// ---- side panel
const sideTab = ref('highlights')
const sideOpen = ref(window.matchMedia('(min-width: 1024px)').matches)
const isWide = ref(window.matchMedia('(min-width: 1024px)').matches)
window.matchMedia('(min-width: 1024px)').addEventListener('change', (e) => (isWide.value = e.matches))
const drawerOpen = computed({ get: () => sideOpen.value && !isWide.value, set: (v) => (sideOpen.value = v) })
const tabCls = 'flex-1 border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary'
function onKey(e: KeyboardEvent) {
  if ((e.target as HTMLElement).closest('input, textarea, select')) return
  if (e.key === 'h' && selection.value) { e.preventDefault(); void addHighlight() }
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col" @keydown="onKey">
    <div v-if="state === 'loading'" class="p-6" aria-busy="true"><Skeleton class="h-6 w-1/2" /><Skeleton class="mt-4 h-[60vh] w-full" /></div>
    <div v-else-if="state === 'notfound'" class="p-6"><EmptyState :icon="FileSearch" :title="$t('reader.notFound')" :body="$t('reader.notFoundBody')"><Button as="RouterLink" to="/app/library" variant="secondary">{{ $t('library.title') }}</Button></EmptyState></div>
    <div v-else-if="state === 'error'" class="p-6"><ErrorState :title="$t('reader.loadError')" :body="err.message" :request-id="err.rid" @retry="load" /></div>
    <template v-else-if="doc && file">
      <!-- Toolbar -->
      <div class="flex flex-wrap items-center gap-2 border-b border-border bg-surface px-3 py-2" role="toolbar" :aria-label="$t('reader.toolbar')">
        <Button variant="ghost" size="icon-sm" :aria-label="$t('common.back')" @click="router.back()"><ArrowLeft /></Button>
        <h1 class="min-w-0 flex-1 truncate text-sm font-semibold" :title="item?.paper.title">{{ item?.paper.title ?? file.filename }}</h1>
        <FileStatus :status="file.status" />
        <div class="flex items-center gap-1" role="group" :aria-label="$t('reader.navigation')">
          <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.prevPage')" :disabled="page <= 1" @click="go(page - 1)"><ChevronLeft /></Button>
          <form class="flex items-center gap-1 text-xs text-muted" @submit.prevent="go(Number(pageInput))"><label class="sr-only" for="page-input">{{ $t('reader.goToPage') }}</label><input id="page-input" v-model="pageInput" inputmode="numeric" class="h-7 w-10 rounded border border-border-strong bg-surface text-center text-xs tabular-nums text-fg" data-testid="page-input" /><span class="tabular-nums" data-testid="page-total">/ {{ total }}</span></form>
          <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.nextPage')" :disabled="page >= total" @click="go(page + 1)"><ChevronRight /></Button>
        </div>
        <div class="flex items-center gap-1" role="group" :aria-label="$t('reader.zoom')">
          <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.zoomOut')" @click="zoom(-0.25)"><Minus /></Button>
          <span class="w-11 text-center text-xs tabular-nums" data-testid="zoom">{{ zoomPct }}%</span>
          <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.zoomIn')" @click="zoom(0.25)"><Plus /></Button>
          <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.fitWidth')" @click="fitWidth"><Maximize2 /></Button>
        </div>
        <form class="relative" role="search" @submit.prevent="find">
          <Search class="pointer-events-none absolute left-2 top-1.5 size-4 text-muted" aria-hidden="true" />
          <label class="sr-only" for="find">{{ $t('reader.find') }}</label>
          <input id="find" v-model="q" type="search" :placeholder="$t('reader.find')" class="h-7 w-44 rounded-md border border-border-strong bg-surface pl-7 pr-2 text-sm placeholder:text-muted" :disabled="file.status !== 'ready'" :title="file.status !== 'ready' ? $t('reader.findUnavailable') : undefined" data-testid="find-input" />
        </form>
        <Button size="sm" :variant="selection ? 'primary' : 'secondary'" :disabled="!selection" data-testid="add-highlight" :title="$t('reader.highlightHint')" @click="addHighlight"><Highlighter />{{ $t('reader.highlight') }}</Button>
        <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.togglePanel')" :aria-pressed="sideOpen" @click="sideOpen = !sideOpen"><PanelRight /></Button>
      </div>
      <div v-if="file.status === 'failed' || file.status === 'no_text' || (file.status === 'ready' && file.status_detail)" class="flex flex-wrap items-center gap-2 border-b px-4 py-2 text-sm" :class="file.status === 'failed' ? 'border-error/40 bg-error-soft text-error' : 'border-warning/40 bg-warning-soft text-warning'" role="status" data-testid="parse-banner">
        <span class="min-w-0 flex-1">{{ file.status === 'ready' ? file.status_detail : `${file.status_detail} ${$t('reader.stillReadable')}` }}</span>
        <Button v-if="file.status !== 'ready'" size="sm" variant="secondary" data-testid="reparse" @click="retry"><RotateCw />{{ $t('common.retry') }}</Button>
      </div>

      <div class="flex min-h-0 flex-1">
        <div class="min-w-0 flex-1">
          <PdfViewer ref="viewer" :doc="doc" :scale="scale" :highlights="highlights" :active-highlight="activeHighlight" :term="term" @page="(n) => (page = n)" @select="(s) => (selection = s)" @highlight-click="(id) => { activeHighlight = id; sideTab = 'highlights'; sideOpen = true }" />
        </div>
        <component :is="isWide ? 'aside' : 'div'" v-if="sideOpen && isWide" class="flex w-96 shrink-0 flex-col border-l border-border bg-surface" :aria-label="$t('reader.panel')">
          <TabsRoot v-model="sideTab" class="flex min-h-0 flex-1 flex-col">
            <TabsList class="flex border-b border-border">
              <TabsTrigger value="highlights" :class="tabCls">{{ $t('reader.highlights') }} ({{ highlights.length }})</TabsTrigger>
              <TabsTrigger value="notes" :class="tabCls">{{ $t('notes.title') }}</TabsTrigger>
              <TabsTrigger value="search" :class="tabCls">{{ $t('reader.results') }}</TabsTrigger>
            </TabsList>
            <TabsContent value="highlights" class="min-h-0 flex-1 overflow-y-auto p-3">
              <p v-if="!highlights.length" class="text-sm text-muted">{{ $t('reader.noHighlights') }}</p>
              <ul class="flex flex-col gap-2" data-testid="highlight-list">
                <HighlightCard v-for="h in highlights" :key="h.id" :h="h" :active="activeHighlight === h.id" @go="gotoHighlight(h)" @changed="(x) => (highlights = highlights.map((o) => (o.id === x.id ? x : o)))" @deleted="(id) => (highlights = highlights.filter((o) => o.id !== id))" />
              </ul>
            </TabsContent>
            <TabsContent value="notes" class="min-h-0 flex-1 overflow-y-auto p-3"><ItemNotes v-if="item" :item-id="item.id" /></TabsContent>
            <TabsContent value="search" class="min-h-0 flex-1 overflow-y-auto p-3">
              <p v-if="hits === null" class="text-sm text-muted">{{ file.status === 'ready' ? $t('reader.searchHint') : $t('reader.findUnavailable') }}</p>
              <p v-else class="mb-2 text-xs text-muted" data-testid="search-count">{{ $t('reader.matches', { n: hitsTotal }) }}</p>
              <ul class="flex flex-col gap-1">
                <li v-for="h in hits ?? []" :key="h.chunk_id"><button class="w-full rounded-md p-2 text-left text-sm hover:bg-surface-muted" @click="go(h.page)"><span class="text-xs text-muted">{{ $t('reader.pageShort', { n: h.page }) }}</span><span class="block">{{ h.snippet }}</span></button></li>
              </ul>
            </TabsContent>
          </TabsRoot>
        </component>
      </div>
      <Drawer v-if="!isWide" v-model:open="drawerOpen" :title="$t('reader.panel')">
        <h3 class="mb-2 text-sm font-semibold">{{ $t('reader.highlights') }} ({{ highlights.length }})</h3>
        <ul class="flex flex-col gap-2"><HighlightCard v-for="h in highlights" :key="h.id" :h="h" :active="activeHighlight === h.id" @go="gotoHighlight(h); sideOpen = false" @changed="(x) => (highlights = highlights.map((o) => (o.id === x.id ? x : o)))" @deleted="(id) => (highlights = highlights.filter((o) => o.id !== id))" /></ul>
        <div v-if="hits" class="mt-4"><h3 class="mb-2 text-sm font-semibold">{{ $t('reader.results') }} · {{ hitsTotal }}</h3><ul><li v-for="h in hits" :key="h.chunk_id"><button class="w-full p-2 text-left text-sm" @click="go(h.page); sideOpen = false">{{ $t('reader.pageShort', { n: h.page }) }} · {{ h.snippet }}</button></li></ul></div>
        <div class="mt-4"><ItemNotes v-if="item" :item-id="item.id" /></div>
      </Drawer>
    </template>
  </div>
</template>
