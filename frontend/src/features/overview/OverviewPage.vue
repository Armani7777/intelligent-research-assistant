<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { BookMarked, FileText, FolderPlus, NotebookPen, Search, Upload, BookOpen, Clock } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PaperRow from '@/features/papers/PaperRow.vue'
import { documents, library, notes, paperById, projects } from '@/lib/prototype'

const router = useRouter()
const isEmpty = computed(() => new URLSearchParams(location.search).get('state') === 'empty')
const stats = computed(() => [
  { key: 'papers', value: library.length, icon: BookMarked, to: '/app/library' },
  { key: 'toRead', value: library.filter((l) => l.status === 'to_read').length, icon: Clock, to: '/app/library?status=to_read' },
  { key: 'notes', value: notes.length, icon: NotebookPen, to: '/app/notes' },
  { key: 'documents', value: documents.length, icon: FileText, to: '/app/documents/d1' },
])
const recent = computed(() => [...library].sort((a, b) => b.addedAt.localeCompare(a.addedAt)).slice(0, 5).map((l) => paperById(l.paperId)!))
const queue = computed(() => library.filter((l) => l.status !== 'read').slice(0, 5).map((l) => ({ item: l, paper: paperById(l.paperId)! })))
const active = projects.filter((p) => p.status === 'active')
</script>

<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:p-6">
    <PageHeader :title="$t('overview.title')">
      <template #actions>
        <Button variant="secondary" size="sm"><Upload />{{ $t('overview.import') }}</Button>
        <Button size="sm" @click="router.push('/app/projects')"><FolderPlus />{{ $t('overview.newProject') }}</Button>
      </template>
    </PageHeader>

    <EmptyState v-if="isEmpty" :icon="FolderPlus" :title="$t('overview.emptyTitle')" :body="$t('overview.emptyBody')">
      <Button><FolderPlus />{{ $t('overview.newProject') }}</Button>
      <Button variant="secondary"><Upload />{{ $t('overview.import') }}</Button>
      <Button variant="secondary" @click="router.push('/app/discover')"><Search />{{ $t('overview.search') }}</Button>
    </EmptyState>

    <template v-else>
      <form class="flex gap-2" role="search" @submit.prevent="router.push('/app/discover')">
        <label for="ov-q" class="sr-only">{{ $t('discover.placeholder') }}</label>
        <input id="ov-q" class="h-11 flex-1 rounded-md border border-border-strong bg-surface px-4 text-[15px] placeholder:text-muted" :placeholder="$t('discover.placeholder')" />
        <Button type="submit" class="h-11 px-5"><Search />{{ $t('discover.submit') }}</Button>
      </form>

      <section class="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Summary">
        <RouterLink v-for="s in stats" :key="s.key" :to="s.to" class="rounded-lg border border-border bg-surface p-4 hover:border-border-strong">
          <div class="flex items-center gap-2 text-sm text-muted"><component :is="s.icon" class="size-4" aria-hidden="true" />{{ $t(`overview.stats.${s.key}`) }}</div>
          <p class="mt-2 text-2xl font-semibold tabular-nums">{{ s.value }}</p>
        </RouterLink>
      </section>

      <div class="grid gap-6 lg:grid-cols-5">
        <section class="lg:col-span-3" aria-labelledby="h-continue">
          <h2 id="h-continue" class="mb-3 text-sm font-semibold">{{ $t('overview.continue') }}</h2>
          <ul class="divide-y divide-border rounded-lg border border-border bg-surface">
            <li v-for="p in active" :key="p.id" class="p-4">
              <RouterLink :to="`/app/projects/${p.id}`" class="font-medium hover:text-primary">{{ p.title }}</RouterLink>
              <p class="mt-1 line-clamp-2 text-sm text-muted">{{ p.question }}</p>
              <p class="mt-2 text-xs text-muted">{{ p.paperIds.length }} papers · {{ $t('common.updated') }} {{ p.updatedAt }}</p>
            </li>
            <li v-for="d in documents" :key="d.id" class="flex items-center gap-3 p-4">
              <FileText class="size-4 text-muted" aria-hidden="true" />
              <RouterLink :to="`/app/documents/${d.id}`" class="flex-1 font-medium hover:text-primary">{{ d.title }}</RouterLink>
              <span class="text-xs text-muted tabular-nums">{{ d.words.toLocaleString('en') }} words</span>
            </li>
          </ul>

          <h2 class="mb-3 mt-6 text-sm font-semibold">{{ $t('overview.recent') }}</h2>
          <ul class="divide-y divide-border rounded-lg border border-border bg-surface">
            <li v-for="p in recent" :key="p.id" class="p-4"><PaperRow :paper="p" compact /></li>
          </ul>
        </section>

        <section class="lg:col-span-2" aria-labelledby="h-queue">
          <h2 id="h-queue" class="mb-3 text-sm font-semibold">{{ $t('overview.queue') }}</h2>
          <ul class="divide-y divide-border rounded-lg border border-border bg-surface">
            <li v-for="q in queue" :key="q.paper.id" class="flex items-start gap-3 p-4">
              <div class="min-w-0 flex-1"><PaperRow :paper="q.paper" compact /></div>
              <div class="flex shrink-0 flex-col items-end gap-2">
                <Badge :tone="q.item.status === 'reading' ? 'primary' : 'neutral'">{{ $t(`library.status.${q.item.status}`) }}</Badge>
                <Button variant="ghost" size="sm" @click="router.push(`/app/read/${q.paper.id}`)"><BookOpen />{{ $t('common.read') }}</Button>
              </div>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </div>
</template>
