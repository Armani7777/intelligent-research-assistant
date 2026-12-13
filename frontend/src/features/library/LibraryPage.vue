<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Folder, FolderOpen, Inbox, Library as LibraryIcon, Tag, Upload, Download, FolderInput, Copy, Trash2, FolderMinus } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PaperMeta from '@/features/papers/PaperMeta.vue'
import { collections, library, paperById, type ReadingStatus } from '@/lib/prototype'
import { shortAuthors } from '@/lib/utils'
import { toast } from '@/lib/toast'

defineOptions({ name: 'LibraryPage' })
const route = useRoute()
const router = useRouter()
const coll = computed(() => String(route.query.c ?? 'all'))
const status = computed(() => (route.query.status as ReadingStatus | undefined) ?? '')
function setQuery(patch: Record<string, string | undefined>) { router.replace({ query: { ...route.query, ...patch } }) }

const tree = computed(() => collections.filter((c) => !c.parentId).map((c) => ({ ...c, children: collections.filter((x) => x.parentId === c.id) })))
const count = (id: string) => library.filter((l) => l.collectionIds.includes(id)).length
const rows = computed(() => library
  .filter((l) => coll.value === 'all' || (coll.value === 'unfiled' ? l.collectionIds.length === 0 : l.collectionIds.includes(coll.value)))
  .filter((l) => !status.value || l.status === status.value)
  .map((l) => ({ item: l, paper: paperById(l.paperId)! })))

const selected = ref<Set<string>>(new Set())
function toggle(id: string) { const s = new Set(selected.value); if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s }
const activeId = ref<string | null>(null)
const active = computed(() => (activeId.value ? paperById(activeId.value) : null))
const confirmDelete = ref(false)
const statusTone = { to_read: 'neutral', reading: 'primary', read: 'success' } as const
const collName = computed(() => coll.value === 'all' ? 'library.allItems' : coll.value === 'unfiled' ? 'library.unfiled' : null)
</script>

<template>
  <div class="flex h-full min-h-0 flex-col lg:flex-row">
    <!-- Collection tree -->
    <aside class="shrink-0 border-b border-border bg-surface p-3 lg:w-60 lg:border-b-0 lg:border-r" :aria-label="$t('library.collections')">
      <p class="px-2 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('library.collections') }}</p>
      <ul class="flex gap-1 overflow-x-auto lg:flex-col" role="tree">
        <li role="treeitem" :aria-selected="coll === 'all'"><button class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-surface-muted aria-[current=true]:bg-primary-soft aria-[current=true]:text-primary" :aria-current="coll === 'all'" @click="setQuery({ c: undefined })"><LibraryIcon class="size-4" />{{ $t('library.allItems') }}<span class="ml-auto text-xs text-muted tabular-nums">{{ library.length }}</span></button></li>
        <li v-for="c in tree" :key="c.id" role="treeitem" :aria-selected="coll === c.id" :aria-expanded="c.children.length ? true : undefined">
          <button class="flex w-full items-center gap-2 whitespace-nowrap rounded-md px-2 py-1.5 text-sm hover:bg-surface-muted aria-[current=true]:bg-primary-soft aria-[current=true]:text-primary" :aria-current="coll === c.id" @click="setQuery({ c: c.id })"><component :is="c.children.length ? FolderOpen : Folder" class="size-4" />{{ c.name }}<span class="ml-auto pl-2 text-xs text-muted tabular-nums">{{ count(c.id) }}</span></button>
          <ul v-if="c.children.length" role="group" class="hidden lg:block">
            <li v-for="ch in c.children" :key="ch.id" role="treeitem" :aria-selected="coll === ch.id"><button class="flex w-full items-center gap-2 rounded-md py-1.5 pl-7 pr-2 text-sm hover:bg-surface-muted aria-[current=true]:bg-primary-soft aria-[current=true]:text-primary" :aria-current="coll === ch.id" @click="setQuery({ c: ch.id })"><Folder class="size-4" />{{ ch.name }}<span class="ml-auto text-xs text-muted tabular-nums">{{ count(ch.id) }}</span></button></li>
          </ul>
        </li>
        <li role="treeitem" :aria-selected="coll === 'unfiled'"><button class="flex w-full items-center gap-2 whitespace-nowrap rounded-md px-2 py-1.5 text-sm hover:bg-surface-muted aria-[current=true]:bg-primary-soft aria-[current=true]:text-primary" :aria-current="coll === 'unfiled'" @click="setQuery({ c: 'unfiled' })"><Inbox class="size-4" />{{ $t('library.unfiled') }}</button></li>
      </ul>
    </aside>

    <!-- Table -->
    <section class="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto p-4 md:p-6">
      <PageHeader :title="collName ? $t(collName) : collections.find((c) => c.id === coll)?.name ?? ''">
        <template #actions>
          <Button variant="secondary" size="sm"><Upload />{{ $t('overview.import') }}</Button>
          <Button variant="secondary" size="sm"><Download />{{ $t('common.export') }}</Button>
        </template>
      </PageHeader>

      <div class="flex flex-wrap items-center gap-2">
        <label class="flex items-center gap-2 text-sm text-muted">{{ $t('library.readingStatus') }}
          <select :value="status" class="h-8 rounded-md border border-border-strong bg-surface px-2 text-sm text-fg" @change="setQuery({ status: ($event.target as HTMLSelectElement).value || undefined })">
            <option value="">All</option><option value="to_read">{{ $t('library.status.to_read') }}</option><option value="reading">{{ $t('library.status.reading') }}</option><option value="read">{{ $t('library.status.read') }}</option>
          </select>
        </label>
        <Badge tone="warning" class="ml-auto"><Copy />{{ $t('library.duplicates', { n: 1 }) }}</Badge>
      </div>

      <div v-if="selected.size" class="flex flex-wrap items-center gap-2 rounded-md border border-primary/40 bg-primary-soft px-3 py-2 text-sm" role="toolbar" aria-label="Bulk actions">
        <span class="font-medium">{{ $t('common.selected', { n: selected.size }) }}</span>
        <Button variant="ghost" size="sm"><FolderInput />{{ $t('common.move') }}</Button>
        <Button variant="ghost" size="sm"><Tag />{{ $t('common.tag') }}</Button>
        <Button variant="ghost" size="sm"><Download />{{ $t('common.export') }} BibTeX</Button>
        <Button v-if="coll !== 'all' && coll !== 'unfiled'" variant="ghost" size="sm" @click="toast('Removed from collection (prototype). Papers stay in library.')"><FolderMinus />{{ $t('library.removeFromCollection') }}</Button>
        <Button variant="ghost" size="sm" class="text-error" @click="confirmDelete = true"><Trash2 />{{ $t('library.deleteEntry') }}</Button>
      </div>

      <EmptyState v-if="rows.length === 0" :icon="Folder" :title="$t('library.empty')" :body="$t('library.emptyHint')" />
      <div v-else class="overflow-x-auto rounded-lg border border-border bg-surface">
        <table class="w-full min-w-[760px] text-sm" data-testid="library-table">
          <thead class="bg-surface-muted text-left text-xs font-medium text-muted">
            <tr><th class="w-10 px-3 py-2"><span class="sr-only">{{ $t('common.select') }}</span></th><th class="px-3 py-2">{{ $t('common.title') }}</th><th class="px-3 py-2">{{ $t('common.authors') }}</th><th class="px-3 py-2">{{ $t('common.year') }}</th><th class="px-3 py-2">{{ $t('library.tags') }}</th><th class="px-3 py-2">{{ $t('common.status') }}</th><th class="px-3 py-2">{{ $t('common.added') }}</th></tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="r in rows" :key="r.paper.id" :class="['cursor-pointer hover:bg-surface-muted/60', activeId === r.paper.id && 'bg-primary-soft/60']" @click="activeId = r.paper.id">
              <td class="px-3 py-2" @click.stop><input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="selected.has(r.paper.id)" :aria-label="`${$t('common.select')}: ${r.paper.title}`" @change="toggle(r.paper.id)" /></td>
              <td class="max-w-sm px-3 py-2"><button class="line-clamp-2 text-left font-medium hover:text-primary" @click.stop="activeId = r.paper.id">{{ r.paper.title }}</button></td>
              <td class="px-3 py-2 text-muted">{{ shortAuthors(r.paper.authors, 2) }}</td>
              <td class="px-3 py-2 tabular-nums">{{ r.paper.year }}</td>
              <td class="px-3 py-2"><div class="flex gap-1"><Badge v-for="t in r.item.tags" :key="t">{{ t }}</Badge></div></td>
              <td class="px-3 py-2"><Badge :tone="statusTone[r.item.status]">{{ $t(`library.status.${r.item.status}`) }}</Badge></td>
              <td class="px-3 py-2 text-muted tabular-nums">{{ r.item.addedAt }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Metadata panel -->
    <aside v-if="active" class="hidden w-96 shrink-0 overflow-y-auto border-l border-border bg-surface p-4 xl:block" :aria-label="$t('library.metadata')">
      <h2 class="font-semibold leading-snug">{{ active.title }}</h2>
      <p class="mb-4 mt-1 text-xs text-muted">{{ active.authors.join(', ') }}</p>
      <PaperMeta :paper="active" />
      <div class="mt-4 flex gap-2"><Button size="sm" @click="$router.push(`/app/read/${active.id}`)">{{ $t('common.read') }}</Button><Button size="sm" variant="secondary" @click="$router.push(`/app/papers/${active.id}`)">{{ $t('paper.details') }}</Button></div>
    </aside>

    <ConfirmDialog v-model:open="confirmDelete" :title="$t('library.deleteEntry') + '?'" body="Deleting removes these papers from every collection and project, together with their notes and highlights. This cannot be undone. (Prototype: nothing is deleted.)" :confirm-label="$t('library.deleteEntry')" @confirm="toast('Nothing deleted (prototype)')" />
  </div>
</template>
