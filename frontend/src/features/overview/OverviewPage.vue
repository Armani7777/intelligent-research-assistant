<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { FolderPlus, Search, FolderKanban, BookOpen, Upload } from 'lucide-vue-next'
import Badge from '@/components/ui/Badge.vue'
import { librarySummary, listItems, type LibraryItem } from '@/lib/library'
import { authorLine } from '@/lib/papers'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ProjectForm from '@/features/projects/ProjectForm.vue'
import { useAuthStore } from '@/lib/auth'
import { useProjectsStore } from '@/lib/projects'
import type { Project } from '@/lib/api/client'
import { useI18n } from 'vue-i18n'

// Real data only: every number here comes from the API (Phase 2 removed the fixture counts).
const { d } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const projects = useProjectsStore()
if (!projects.loaded) projects.refresh().catch(() => {})
const formOpen = ref(false)
const q = ref('')
const name = computed(() => auth.user?.display_name || auth.user?.email?.split('@')[0] || '')
const recent = computed(() => projects.active.slice(0, 6))
const summary = ref<Awaited<ReturnType<typeof librarySummary>> | null>(null)
const queue = ref<LibraryItem[]>([])
onMounted(async () => {
  try {
    const [s, reading, toRead] = await Promise.all([librarySummary(), listItems({ status: 'reading', per_page: 10 }), listItems({ status: 'to_read', per_page: 10 })])
    summary.value = s
    queue.value = [...reading.results, ...toRead.results].slice(0, 5)
  } catch { summary.value = null }
})
async function onSaved(p: Project) { await projects.refresh(); router.push(`/app/projects/${p.id}`) }
</script>

<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:p-6">
    <PageHeader :title="$t('overview.greeting', { name })" :prototype="false">
      <template #actions><Button size="sm" @click="formOpen = true"><FolderPlus />{{ $t('overview.newProject') }}</Button></template>
    </PageHeader>

    <form class="flex gap-2" role="search" @submit.prevent="router.push({ path: '/app/discover', query: q.trim() ? { q: q.trim() } : {} })">
      <label for="ov-q" class="sr-only">{{ $t('discover.placeholder') }}</label>
      <input id="ov-q" v-model="q" class="h-11 flex-1 rounded-md border border-border-strong bg-surface px-4 text-[15px] placeholder:text-muted" :placeholder="$t('discover.placeholder')" />
      <Button type="submit" class="h-11 px-5"><Search />{{ $t('discover.submit') }}</Button>
    </form>

    <section v-if="summary" aria-labelledby="h-library" class="grid gap-3 md:grid-cols-[16rem_1fr]">
      <div class="rounded-lg border border-border bg-surface p-4">
        <h2 id="h-library" class="text-sm font-semibold">{{ $t('library.title') }}</h2>
        <p class="mt-2 text-2xl font-semibold tabular-nums" data-testid="library-total">{{ summary.total.toLocaleString('en') }}</p>
        <p class="text-xs text-muted">{{ $t('overview.libraryBreakdown', { reading: summary.by_status.reading ?? 0, toRead: summary.by_status.to_read ?? 0, read: summary.by_status.read ?? 0 }) }}</p>
        <div class="mt-3 flex flex-wrap gap-2">
          <Button as="RouterLink" to="/app/library" variant="secondary" size="sm"><BookOpen />{{ $t('overview.openLibrary') }}</Button>
          <Button as="RouterLink" to="/app/library?import=1" variant="ghost" size="sm"><Upload />{{ $t('overview.import') }}</Button>
        </div>
      </div>
      <div class="rounded-lg border border-border bg-surface p-4">
        <h2 class="text-sm font-semibold">{{ $t('overview.readingQueue') }}</h2>
        <p v-if="!queue.length" class="mt-2 text-sm text-muted">{{ $t('overview.queueEmpty') }}</p>
        <ul v-else class="mt-2 divide-y divide-border" data-testid="reading-queue">
          <li v-for="it in queue" :key="it.id" class="flex items-center gap-2 py-2">
            <div class="min-w-0 flex-1"><RouterLink :to="`/app/papers/${it.paper.id}`" class="line-clamp-1 text-sm font-medium hover:text-primary">{{ it.paper.title }}</RouterLink><p class="truncate text-xs text-muted">{{ authorLine(it.paper, 2) }} · {{ it.paper.year ?? '—' }}</p></div>
            <Badge :tone="it.status === 'reading' ? 'primary' : 'neutral'">{{ $t(`library.status.${it.status}`) }}</Badge>
          </li>
        </ul>
      </div>
    </section>

    <div v-if="!projects.loaded" class="grid gap-3 md:grid-cols-2" aria-busy="true"><Skeleton v-for="i in 2" :key="i" class="h-24" /></div>
    <EmptyState v-else-if="!projects.active.length" :icon="FolderPlus" :title="$t('overview.emptyTitle')" :body="$t('overview.emptyBody')" data-testid="overview-empty">
      <Button @click="formOpen = true"><FolderPlus />{{ $t('overview.newProject') }}</Button>
      <Button variant="secondary" @click="router.push('/app/discover')"><Search />{{ $t('overview.search') }}</Button>
    </EmptyState>
    <section v-else aria-labelledby="h-continue">
      <div class="mb-3 flex items-baseline gap-2">
        <h2 id="h-continue" class="text-sm font-semibold">{{ $t('overview.continue') }}</h2>
        <span class="text-xs text-muted" data-testid="active-count">{{ $t('overview.activeCount', { n: projects.active.length }) }}</span>
        <RouterLink to="/app/projects" class="ml-auto text-sm text-primary hover:underline">{{ $t('overview.allProjects') }}</RouterLink>
      </div>
      <ul class="grid gap-3 md:grid-cols-2">
        <li v-for="p in recent" :key="p.id" class="rounded-lg border border-border bg-surface p-4">
          <RouterLink :to="`/app/projects/${p.id}`" class="flex items-center gap-2 font-medium hover:text-primary"><FolderKanban class="size-4 text-muted" aria-hidden="true" />{{ p.title }}</RouterLink>
          <p v-if="p.question" class="mt-1 line-clamp-2 text-sm text-muted">{{ p.question }}</p>
          <p class="mt-2 text-xs text-muted">{{ $t('common.updated') }} {{ d(new Date(p.updated_at), 'short') }}</p>
        </li>
      </ul>
    </section>
    <ProjectForm v-model:open="formOpen" @saved="onSaved" />
  </div>
</template>
