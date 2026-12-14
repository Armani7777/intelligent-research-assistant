<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Folder, FolderOpen, FolderPlus, Inbox, Library as LibraryIcon, Tag as TagIcon, Upload, Download, Trash2, FolderMinus, Pencil, ChevronLeft, ChevronRight, Search, BookmarkX } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import Drawer from '@/components/ui/Drawer.vue'
import ImportDialog from './ImportDialog.vue'
import ItemPanel from './ItemPanel.vue'
import {
  bulkAction, createCollection, deleteCollection, exportUrl, getItem, listItems, renameCollection, READING_STATUSES,
  useLibraryStore, type BulkAction, type ExportFormat, type ItemQuery, type LibraryItem,
} from '@/lib/library'
import { authorLine } from '@/lib/papers'
import { useProjectsStore } from '@/lib/projects'
import { ApiError } from '@/lib/api/client'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

defineOptions({ name: 'LibraryPage' })
const { t, d } = useI18n()
const route = useRoute()
const router = useRouter()
const lib = useLibraryStore()
const projects = useProjectsStore()
if (!projects.loaded) projects.refresh().catch(() => {})

// ---- URL state
const str = (k: string) => (typeof route.query[k] === 'string' ? (route.query[k] as string) : '')
const coll = computed(() => str('c'))
const tag = computed(() => str('tag'))
const status = computed(() => str('status'))
const sort = computed(() => (str('sort') || 'added') as 'added' | 'title' | 'year')
const page = computed(() => Math.max(1, Number(str('page')) || 1))
const itemId = computed(() => str('item'))
function setQuery(patch: Record<string, string | undefined>, resetPage = true) {
  router.replace({ query: { ...route.query, ...(resetPage ? { page: undefined } : {}), ...patch } })
}
const qInput = ref(str('q'))
let qTimer: ReturnType<typeof setTimeout> | undefined
watch(qInput, (v) => { clearTimeout(qTimer); qTimer = setTimeout(() => setQuery({ q: v.trim() || undefined }), 300) })

// ---- data
const PER_PAGE = 50
const items = ref<LibraryItem[] | null>(null)
const total = ref(0)
const error = ref<{ message: string; rid: string } | null>(null)
async function load() {
  error.value = null
  const query: ItemQuery = { sort: sort.value, page: page.value, per_page: PER_PAGE }
  if (str('q')) query.q = str('q')
  if (coll.value) query.collection = coll.value
  if (tag.value) query.tag = tag.value
  if (status.value) query.status = status.value as LibraryItem['status']
  try {
    const r = await listItems(query)
    items.value = r.results
    total.value = r.total
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) { setQuery({ c: undefined, tag: undefined }); return }
    error.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }
  }
}
watch(() => [route.query.q, coll.value, tag.value, status.value, sort.value, page.value, lib.version], load, { immediate: true })
onMounted(() => { lib.refresh().catch(() => {}); if (str('import')) importOpen.value = true })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PER_PAGE)))

// ---- selection & active item
const selected = ref<Set<string>>(new Set())
watch(() => [coll.value, tag.value, status.value, route.query.q], () => (selected.value = new Set()))
function toggle(id: string) { const s = new Set(selected.value); if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s }
const allSelected = computed(() => !!items.value?.length && items.value.every((i) => selected.value.has(i.id)))
function toggleAll() { selected.value = allSelected.value ? new Set() : new Set(items.value?.map((i) => i.id)) }
const active = ref<LibraryItem | null>(null)
watch(itemId, async (id) => {
  if (!id) { active.value = null; return }
  active.value = items.value?.find((i) => i.id === id) ?? null
  try { active.value = await getItem(id) } catch { active.value = null; setQuery({ item: undefined }, false) }
}, { immediate: true })
const openItem = (id: string) => setQuery({ item: id }, false)
const closeItem = () => setQuery({ item: undefined }, false)
const isWide = ref(window.matchMedia('(min-width: 1280px)').matches)
window.matchMedia('(min-width: 1280px)').addEventListener('change', (e) => (isWide.value = e.matches))
// With the side panel open, the table keeps title, year and status; the panel shows the rest.
const compact = computed(() => !!active.value && isWide.value)
const drawerOpen = computed({ get: () => !!active.value && !isWide.value, set: (v) => { if (!v) closeItem() } })
function onUpdated(it: LibraryItem) {
  active.value = it
  if (items.value) items.value = items.value.map((x) => (x.id === it.id ? it : x))
}
function onDeleted() { closeItem() }

// ---- collections tree
const tree = computed(() => {
  const all = lib.collections
  const kids = (pid: string | null): { c: (typeof all)[number]; depth: number }[] =>
    all.filter((c) => (c.parent_id ?? null) === pid).flatMap((c) => [{ c, depth: pid ? 1 : 0 }, ...kids(c.id).map((x) => ({ ...x, depth: x.depth + 1 }))])
  return kids(null)
})
const currentColl = computed(() => lib.collections.find((c) => c.id === coll.value) ?? null)
const currentTag = computed(() => lib.tags.find((x) => x.id === tag.value) ?? null)
const heading = computed(() => currentColl.value?.name ?? (coll.value === 'none' ? t('library.unfiled') : currentTag.value ? `#${currentTag.value.name}` : t('library.allItems')))
const newCollOpen = ref(false)
const newCollName = ref('')
const renameOpen = ref(false)
const renameValue = ref('')
const deleteCollOpen = ref(false)
async function addCollection() {
  const name = newCollName.value.trim()
  if (!name) return
  try {
    const c = await createCollection(name, currentColl.value?.id ?? null)
    newCollName.value = ''
    newCollOpen.value = false
    await lib.refresh()
    setQuery({ c: c.id, tag: undefined })
  } catch (e) { toast(e instanceof ApiError ? (e.body.fields.name?.[0] ?? e.body.message) : String(e), 'error') }
}
async function doRename() {
  if (!currentColl.value || !renameValue.value.trim()) return
  try { await renameCollection(currentColl.value.id, renameValue.value.trim()); renameOpen.value = false; await lib.refresh() } catch (e) { toast(e instanceof ApiError ? (e.body.fields.name?.[0] ?? e.body.message) : String(e), 'error') }
}
async function doDeleteColl() {
  if (!currentColl.value) return
  await deleteCollection(currentColl.value.id)
  toast(t('library.collectionDeleted'))
  setQuery({ c: undefined })
  lib.changed()
}

// ---- bulk
const confirmDelete = ref(false)
async function runBulk(action: BulkAction, value = '', msg?: string) {
  if (!selected.value.size || (action !== 'delete' && !value)) return
  try {
    const r = await bulkAction([...selected.value], action, value)
    toast(msg ?? t('library.bulkDone', { n: r.affected }), 'success')
    if (action === 'delete') selected.value = new Set()
    lib.changed()
  } catch (e) { toast(e instanceof ApiError ? e.body.message : String(e), 'error') }
}
const bulkTag = ref('')
function exportHref(fmt: ExportFormat, ids?: string[]) {
  return exportUrl(fmt, ids ? { ids } : { collection: currentColl.value?.id, tag: currentTag.value?.id })
}
const importOpen = ref(false)
watch(importOpen, (v) => { if (!v && str('import')) setQuery({ import: undefined }, false) })
const statusTone = { to_read: 'neutral', reading: 'primary', read: 'success' } as const
const treeBtn = 'flex w-full items-center gap-2 whitespace-nowrap rounded-md px-2 py-1.5 text-sm hover:bg-surface-muted aria-[current=true]:bg-primary-soft aria-[current=true]:text-primary'
</script>

<template>
  <div class="flex h-full min-h-0 flex-col lg:flex-row">
    <!-- Collections and tags -->
    <nav class="shrink-0 overflow-y-auto border-b border-border bg-surface p-3 lg:w-60 lg:border-b-0 lg:border-r" :aria-label="$t('library.collections')">
      <div class="flex items-center justify-between px-2 pb-2">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">{{ $t('library.collections') }}</p>
        <Button variant="ghost" size="icon-sm" :aria-label="currentColl ? $t('library.newSubCollection', { name: currentColl.name }) : $t('library.newCollection')" data-testid="new-collection" @click="newCollOpen = !newCollOpen"><FolderPlus /></Button>
      </div>
      <form v-if="newCollOpen" class="mb-2 flex gap-1 px-1" @submit.prevent="addCollection">
        <label class="sr-only" for="new-coll">{{ $t('library.collectionName') }}</label>
        <input id="new-coll" v-model="newCollName" maxlength="120" :placeholder="currentColl ? $t('library.inside', { name: currentColl.name }) : $t('library.collectionName')" class="h-8 min-w-0 flex-1 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="new-collection-name" />
        <Button type="submit" size="sm" :disabled="!newCollName.trim()">{{ $t('common.add') }}</Button>
      </form>
      <ul class="flex gap-1 overflow-x-auto lg:flex-col">
        <li><button :class="treeBtn" :aria-current="!coll && !tag" @click="setQuery({ c: undefined, tag: undefined })"><LibraryIcon class="size-4" />{{ $t('library.allItems') }}</button></li>
        <li v-for="{ c, depth } in tree" :key="c.id">
          <button :class="treeBtn" :style="{ paddingLeft: `${0.5 + depth * 1.1}rem` }" :aria-current="coll === c.id" @click="setQuery({ c: c.id, tag: undefined })"><component :is="coll === c.id ? FolderOpen : Folder" class="size-4 shrink-0" /><span class="truncate">{{ c.name }}</span><span class="ml-auto pl-2 text-xs text-muted tabular-nums">{{ c.item_count }}</span></button>
        </li>
        <li><button :class="treeBtn" :aria-current="coll === 'none'" @click="setQuery({ c: 'none', tag: undefined })"><Inbox class="size-4" />{{ $t('library.unfiled') }}</button></li>
      </ul>
      <template v-if="lib.tags.length">
        <p class="px-2 pb-2 pt-4 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('library.tags') }}</p>
        <ul class="flex flex-wrap gap-1 px-1">
          <li v-for="tg in lib.tags" :key="tg.id"><button class="inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-xs" :class="tag === tg.id ? 'border-primary bg-primary-soft text-primary' : 'border-border bg-surface-muted text-muted hover:text-fg'" :aria-pressed="tag === tg.id" @click="setQuery({ tag: tag === tg.id ? undefined : tg.id, c: undefined })"><TagIcon class="size-3" />{{ tg.name }} <span class="tabular-nums">{{ tg.item_count }}</span></button></li>
        </ul>
      </template>
    </nav>

    <!-- Items -->
    <section class="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto p-4 md:p-6">
      <PageHeader :title="heading" :prototype="false">
        <template #actions>
          <template v-if="currentColl">
            <Button variant="ghost" size="sm" @click="renameValue = currentColl.name; renameOpen = true"><Pencil />{{ $t('library.rename') }}</Button>
            <Button variant="ghost" size="sm" class="text-error" @click="deleteCollOpen = true"><Trash2 />{{ $t('library.deleteCollection') }}</Button>
          </template>
          <Button variant="secondary" size="sm" data-testid="open-import" @click="importOpen = true"><Upload />{{ $t('overview.import') }}</Button>
          <div class="flex items-center gap-1" role="group" :aria-label="$t('common.export')">
            <Download class="size-4 text-muted" aria-hidden="true" />
            <Button v-for="f in (['bibtex', 'ris', 'csv'] as const)" :key="f" as="a" :href="exportHref(f)" download variant="secondary" size="sm" :data-testid="`export-${f}`">{{ f === 'bibtex' ? 'BibTeX' : f.toUpperCase() }}</Button>
          </div>
        </template>
      </PageHeader>
      <form v-if="renameOpen" class="flex max-w-md gap-2" @submit.prevent="doRename"><label class="sr-only" for="rename-coll">{{ $t('library.collectionName') }}</label><input id="rename-coll" v-model="renameValue" maxlength="120" class="h-8 flex-1 rounded-md border border-border-strong bg-surface px-2 text-sm" /><Button type="submit" size="sm">{{ $t('common.save') }}</Button><Button variant="ghost" size="sm" @click="renameOpen = false">{{ $t('common.cancel') }}</Button></form>

      <div class="flex flex-wrap items-center gap-2">
        <div class="relative min-w-[14rem] flex-1">
          <Search class="pointer-events-none absolute left-2.5 top-2 size-4 text-muted" aria-hidden="true" />
          <label class="sr-only" for="lib-q">{{ $t('library.searchPlaceholder') }}</label>
          <input id="lib-q" v-model="qInput" type="search" :placeholder="$t('library.searchPlaceholder')" class="h-8 w-full rounded-md border border-border-strong bg-surface pl-8 pr-2 text-sm placeholder:text-muted" />
        </div>
        <label class="flex items-center gap-2 text-sm text-muted">{{ $t('library.readingStatus') }}
          <select :value="status" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm text-fg" data-testid="status-filter" @change="setQuery({ status: ($event.target as HTMLSelectElement).value || undefined })">
            <option value="">{{ $t('common.all') }}</option><option v-for="s in READING_STATUSES" :key="s" :value="s">{{ $t(`library.status.${s}`) }}</option>
          </select>
        </label>
        <label class="flex items-center gap-2 text-sm text-muted">{{ $t('library.sort') }}
          <select :value="sort" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm text-fg" @change="setQuery({ sort: ($event.target as HTMLSelectElement).value === 'added' ? undefined : ($event.target as HTMLSelectElement).value })">
            <option value="added">{{ $t('library.sortAdded') }}</option><option value="title">{{ $t('common.title') }}</option><option value="year">{{ $t('library.sortYear') }}</option>
          </select>
        </label>
      </div>

      <div v-if="selected.size" class="flex flex-wrap items-center gap-2 rounded-md border border-primary/40 bg-primary-soft px-3 py-2 text-sm" role="toolbar" :aria-label="$t('common.bulkActions')" data-testid="bulk-bar">
        <span class="font-medium">{{ $t('common.selected', { n: selected.size }) }}</span>
        <label class="sr-only" for="bulk-status">{{ $t('library.readingStatus') }}</label>
        <select id="bulk-status" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="bulk-status" @change="runBulk('set_status', ($event.target as HTMLSelectElement).value); ($event.target as HTMLSelectElement).value = ''">
          <option value="">{{ $t('library.setStatus') }}</option><option v-for="s in READING_STATUSES" :key="s" :value="s">{{ $t(`library.status.${s}`) }}</option>
        </select>
        <label class="sr-only" for="bulk-coll">{{ $t('library.addToCollection') }}</label>
        <select id="bulk-coll" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="bulk-collection" @change="runBulk('add_to_collection', ($event.target as HTMLSelectElement).value); ($event.target as HTMLSelectElement).value = ''">
          <option value="">{{ $t('library.addToCollection') }}</option><option v-for="c in lib.collections" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
        <label class="sr-only" for="bulk-proj">{{ $t('library.addToProject') }}</label>
        <select id="bulk-proj" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm" @change="runBulk('add_to_project', ($event.target as HTMLSelectElement).value); ($event.target as HTMLSelectElement).value = ''">
          <option value="">{{ $t('library.addToProject') }}</option><option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option>
        </select>
        <form class="flex gap-1" @submit.prevent="runBulk('add_tag', bulkTag.trim()); bulkTag = ''">
          <label class="sr-only" for="bulk-tag">{{ $t('library.addTag') }}</label>
          <input id="bulk-tag" v-model="bulkTag" maxlength="60" :placeholder="$t('library.tagPlaceholderOne')" class="h-8 w-28 rounded-md border border-border-strong bg-surface px-2 text-sm" />
          <Button type="submit" variant="ghost" size="sm" :disabled="!bulkTag.trim()"><TagIcon />{{ $t('common.tag') }}</Button>
        </form>
        <Button v-if="currentColl" variant="ghost" size="sm" @click="runBulk('remove_from_collection', currentColl.id)"><FolderMinus />{{ $t('library.removeFromCollection') }}</Button>
        <Button as="a" :href="exportHref('bibtex', [...selected])" download variant="ghost" size="sm"><Download />BibTeX</Button>
        <Button variant="ghost" size="sm" class="text-error" @click="confirmDelete = true"><Trash2 />{{ $t('library.deleteEntry') }}</Button>
      </div>

      <ErrorState v-if="error" :title="$t('states.errorTitle')" :body="error.message" :request-id="error.rid" @retry="load" />
      <div v-else-if="items === null" class="flex flex-col gap-2" aria-busy="true"><Skeleton v-for="i in 5" :key="i" class="h-10 w-full" /></div>
      <EmptyState v-else-if="!items.length" :icon="str('q') || status || tag ? BookmarkX : Folder" :title="str('q') || status || tag || coll ? $t('library.emptyFiltered') : $t('library.empty')" :body="str('q') || status || tag || coll ? undefined : $t('library.emptyHint')" data-testid="library-empty">
        <template v-if="!(str('q') || status || tag || coll)">
          <Button as="RouterLink" to="/app/discover"><Search />{{ $t('overview.search') }}</Button>
          <Button variant="secondary" @click="importOpen = true"><Upload />{{ $t('overview.import') }}</Button>
        </template>
      </EmptyState>
      <template v-else>
        <div class="overflow-x-auto rounded-lg border border-border bg-surface">
          <table class="w-full text-sm" :class="compact ? 'min-w-[420px]' : 'min-w-[760px]'" data-testid="library-table">
            <thead class="bg-surface-muted text-left text-xs font-medium text-muted">
              <tr>
                <th class="w-10 px-3 py-2"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="allSelected" :aria-label="$t('common.selectAll')" @change="toggleAll" /></th>
                <th class="px-3 py-2">{{ $t('common.title') }}</th><th v-if="!compact" class="px-3 py-2">{{ $t('common.authors') }}</th><th class="px-3 py-2">{{ $t('common.year') }}</th><th v-if="!compact" class="px-3 py-2">{{ $t('library.tags') }}</th><th class="px-3 py-2">{{ $t('common.status') }}</th><th v-if="!compact" class="px-3 py-2">{{ $t('common.added') }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-border">
              <tr v-for="it in items" :key="it.id" :class="['hover:bg-surface-muted/60', itemId === it.id && 'bg-primary-soft/60']">
                <td class="px-3 py-2"><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="selected.has(it.id)" :aria-label="`${$t('common.select')}: ${it.paper.title}`" @change="toggle(it.id)" /></td>
                <td class="max-w-sm px-3 py-2"><button class="line-clamp-2 text-left font-medium hover:text-primary" :aria-current="itemId === it.id" @click="openItem(it.id)">{{ it.paper.title }}</button><span v-if="it.note_count" class="text-xs text-muted">{{ $t('library.noteCount', { n: it.note_count }) }}</span></td>
                <td v-if="!compact" class="px-3 py-2 text-muted">{{ authorLine(it.paper, 2) || '—' }}</td>
                <td class="px-3 py-2 tabular-nums">{{ it.paper.year ?? '—' }}</td>
                <td v-if="!compact" class="px-3 py-2"><div class="flex flex-wrap gap-1"><Badge v-for="tg in it.tags" :key="tg.id">{{ tg.name }}</Badge></div></td>
                <td class="whitespace-nowrap px-3 py-2"><Badge :tone="statusTone[it.status]">{{ $t(`library.status.${it.status}`) }}</Badge></td>
                <td v-if="!compact" class="whitespace-nowrap px-3 py-2 text-muted tabular-nums">{{ d(new Date(it.added_at), 'short') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="flex items-center justify-between text-sm text-muted">
          <span data-testid="library-count">{{ $t('library.itemCount', { n: total }) }}</span>
          <nav v-if="totalPages > 1" class="flex items-center gap-2" :aria-label="$t('discover.pagination')">
            <Button variant="secondary" size="sm" :disabled="page <= 1" @click="setQuery({ page: page - 1 > 1 ? String(page - 1) : undefined }, false)"><ChevronLeft />{{ $t('discover.prev') }}</Button>
            <span class="tabular-nums">{{ $t('discover.pageOf', { n: page, total: totalPages }) }}</span>
            <Button variant="secondary" size="sm" :disabled="page >= totalPages" @click="setQuery({ page: String(page + 1) }, false)">{{ $t('discover.next') }}<ChevronRight /></Button>
          </nav>
        </div>
      </template>
    </section>

    <aside v-if="active && isWide" class="w-96 shrink-0 overflow-y-auto border-l border-border bg-surface p-4" :aria-label="$t('library.metadata')">
      <ItemPanel :item="active" @updated="onUpdated" @deleted="onDeleted" @close="closeItem" />
    </aside>
    <Drawer v-if="active && !isWide" v-model:open="drawerOpen" :title="$t('library.metadata')">
      <ItemPanel :item="active" @updated="onUpdated" @deleted="onDeleted" @close="closeItem" />
    </Drawer>

    <ImportDialog v-model:open="importOpen" :collection-id="currentColl?.id ?? null" />
    <ConfirmDialog v-model:open="confirmDelete" :title="$t('library.deleteManyTitle', { n: selected.size })" :body="$t('library.deleteBody')" :confirm-label="$t('library.deleteEntry')" @confirm="runBulk('delete', '', $t('library.deletedMany', { n: selected.size }))" />
    <ConfirmDialog v-model:open="deleteCollOpen" :title="$t('library.deleteCollectionTitle', { name: currentColl?.name ?? '' })" :body="$t('library.deleteCollectionBody')" :confirm-label="$t('library.deleteCollection')" @confirm="doDeleteColl" />
  </div>
</template>
