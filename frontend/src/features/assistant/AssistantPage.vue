<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookOpen, FileText, Info, Search, SearchX } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { assistantStatus, markTerms, searchPassages, type PassageResponse } from '@/lib/algorithms'
import { useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'
import { ApiError } from '@/lib/api/client'

defineOptions({ name: 'AssistantPage' })
const route = useRoute()
const router = useRouter()
const projects = useProjectsStore()
const ws = useWorkspaceStore()
const q = ref(typeof route.query.q === 'string' ? route.query.q : '')
const scope = ref(typeof route.query.project === 'string' ? route.query.project : (ws.projectId ?? ''))
const status = ref<{ configured: boolean; message: string } | null>(null)
const data = ref<PassageResponse | null>(null)
const loading = ref(false)
const error = ref<{ message: string; rid: string } | null>(null)
onMounted(async () => { status.value = await assistantStatus().catch(() => null); if (!projects.loaded) await projects.refresh().catch(() => {}) })
const activeQ = computed(() => (typeof route.query.q === 'string' ? route.query.q : ''))
async function run() {
  if (!activeQ.value) { data.value = null; return }
  loading.value = true
  error.value = null
  try {
    const project = typeof route.query.project === 'string' ? route.query.project : undefined
    data.value = await searchPassages({ q: activeQ.value, project, k: 20 })
  } catch (e) {
    error.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }
  } finally { loading.value = false }
}
watch(() => [route.query.q, route.query.project], run, { immediate: true })
function submit() {
  router.replace({ query: { q: q.value.trim() || undefined, project: scope.value || undefined } })
}
</script>
<template>
  <div class="mx-auto flex max-w-4xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('assistant.title')" :subtitle="$t('assistant.subtitle')" :prototype="false" />
    <div class="flex items-start gap-2 rounded-md border border-border bg-surface-muted p-3 text-sm" role="note" data-testid="assistant-status">
      <Info class="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
      <p><strong class="font-medium">{{ $t('assistant.notConfigured') }}</strong> {{ $t('assistant.notConfiguredBody') }}</p>
    </div>
    <form class="flex flex-wrap gap-2" role="search" @submit.prevent="submit">
      <label class="sr-only" for="ask">{{ $t('assistant.placeholder') }}</label>
      <input id="ask" v-model="q" maxlength="300" class="h-11 min-w-[16rem] flex-1 rounded-md border border-border-strong bg-surface px-4 text-[15px] placeholder:text-muted" :placeholder="$t('assistant.placeholder')" data-testid="ask-input" />
      <label class="sr-only" for="scope">{{ $t('assistant.scope') }}</label>
      <select id="scope" v-model="scope" class="h-11 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="ask-scope">
        <option value="">{{ $t('assistant.wholeLibrary') }}</option>
        <option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option>
      </select>
      <Button type="submit" class="h-11 px-5"><Search />{{ $t('assistant.find') }}</Button>
    </form>
    <ErrorState v-if="error" :title="$t('states.errorTitle')" :body="error.message" :request-id="error.rid" @retry="run" />
    <div v-else-if="loading" class="flex flex-col gap-2" aria-busy="true"><Skeleton v-for="i in 3" :key="i" class="h-24 w-full" /></div>
    <EmptyState v-else-if="!activeQ" :icon="Search" :title="$t('assistant.emptyTitle')" :body="$t('assistant.emptyBody')" />
    <EmptyState v-else-if="data && !data.results.length" :icon="SearchX" :title="$t('assistant.noResults')" :body="$t('assistant.noResultsBody')" data-testid="no-passages" />
    <template v-else-if="data">
      <p class="text-sm text-muted" aria-live="polite" data-testid="passage-count">{{ $t('assistant.count', { n: data.results.length, total: data.total_candidates }) }}</p>
      <ol class="flex flex-col gap-2" data-testid="passages">
        <li v-for="(p, i) in data.results" :key="(p.chunk_id ?? p.paper_id) + p.source" class="rounded-lg border border-border bg-surface p-4">
          <div class="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span class="tabular-nums">{{ i + 1 }}.</span>
            <Badge v-if="p.source === 'pdf'" tone="primary"><FileText />{{ $t('assistant.pdfPage', { n: p.page }) }}</Badge>
            <Badge v-else>{{ $t('assistant.abstract') }}</Badge>
            <RouterLink :to="`/app/papers/${p.paper_id}`" class="min-w-0 truncate font-medium text-fg hover:text-primary">{{ p.paper_title }}</RouterLink>
          </div>
          <p class="mt-2 line-clamp-6 whitespace-pre-line font-serif text-[15px] leading-relaxed"><template v-for="(part, j) in markTerms(p.text, activeQ)" :key="j"><mark v-if="part.hit" class="rounded-sm bg-warning-soft text-fg">{{ part.t }}</mark><template v-else>{{ part.t }}</template></template></p>
          <div v-if="p.file_id" class="mt-2"><Button as="RouterLink" :to="`/app/read/${p.file_id}?page=${p.page}`" size="sm" variant="secondary" data-testid="open-at-page"><BookOpen />{{ $t('assistant.openAtPage', { n: p.page }) }}</Button></div>
        </li>
      </ol>
      <p class="text-xs text-muted">{{ $t('assistant.algorithm', { id: data.algorithm.id, v: data.algorithm.version }) }}</p>
    </template>
  </div>
</template>
