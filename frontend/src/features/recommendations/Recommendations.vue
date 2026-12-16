<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { AlertTriangle, CheckCircle2, Loader2, Sparkles } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SaveToLibrary from '@/features/library/SaveToLibrary.vue'
import { listAlgorithms, recommend, type Algorithm, type RecommendationResponse } from '@/lib/algorithms'
import { authorLine } from '@/lib/papers'
import { ApiError } from '@/lib/api/client'

/** Recommendations from a registered algorithm. Seeds are either library items or a project's papers. */
const props = withDefaults(defineProps<{ seedItemIds?: string[]; projectId?: string; k?: number; compact?: boolean }>(), { seedItemIds: () => [], projectId: undefined, k: 20, compact: false })
const data = ref<RecommendationResponse | null>(null)
const busy = ref(false)
const error = ref('')
const algorithms = ref<Algorithm[]>([])
const algorithm = ref('')
// The paper-2 model needs the project text and the OpenAlex graph, so it is offered where a project is the scope.
const choices = computed(() => algorithms.value.filter((a) => a.capability === 'recommendation' && (props.projectId || a.id !== 'text-graph-ppr')))
const chosen = computed(() => choices.value.find((a) => a.id === algorithm.value))
onMounted(async () => {
  try {
    algorithms.value = await listAlgorithms()
    algorithm.value = choices.value.find((a) => a.default)?.id ?? choices.value[0]?.id ?? ''
  } catch { /* the default algorithm still runs */ }
})
watch(() => [props.projectId, props.seedItemIds.join(), algorithm.value], () => { data.value = null; error.value = '' })
async function run() {
  busy.value = true
  error.value = ''
  const alg = algorithm.value ? { algorithm: algorithm.value } : {}
  try {
    data.value = await recommend(props.projectId ? { project_id: props.projectId, k: props.k, ...alg } : { seed_item_ids: props.seedItemIds, k: props.k, ...alg })
  } catch (e) {
    error.value = e instanceof ApiError ? (Object.values(e.body.fields)[0]?.[0] ?? e.body.message) : String(e)
  } finally { busy.value = false }
}
</script>
<template>
  <div class="flex flex-col gap-3" data-testid="recommendations">
    <div v-if="!compact && choices.length > 1" class="flex flex-wrap items-center gap-2">
      <label for="rec-algorithm" class="text-sm font-medium">{{ $t('recs.algorithm') }}</label>
      <select id="rec-algorithm" v-model="algorithm" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm" data-testid="rec-algorithm">
        <option v-for="a in choices" :key="a.id" :value="a.id">{{ $t(`recs.alg.${a.id}`, a.id) }} (v{{ a.version }}){{ a.default ? ` · ${$t('recs.default')}` : '' }}</option>
      </select>
      <Badge v-if="algorithm === 'text-graph-ppr'" tone="success" data-testid="paper2-connected"><CheckCircle2 />{{ $t('recs.paper2Connected') }}</Badge>
    </div>
    <p v-if="!compact && chosen" class="max-w-prose text-xs text-muted" data-testid="rec-description">{{ chosen.description }}</p>
    <div class="flex flex-wrap items-center gap-2">
      <Button :size="compact ? 'sm' : 'md'" :variant="data ? 'secondary' : 'primary'" :disabled="busy" data-testid="run-recommendations" @click="run"><Loader2 v-if="busy" class="animate-spin" /><Sparkles v-else />{{ data ? $t('recs.refresh') : $t('recs.find') }}</Button>
      <p v-if="!compact" class="text-xs text-muted">{{ algorithm === 'text-graph-ppr' ? $t('recs.howGraph') : $t('recs.how') }}</p>
    </div>
    <p v-if="error" class="text-sm text-error" role="alert">{{ error }}</p>
    <EmptyState v-else-if="data && !data.results.length" :title="$t('recs.none')" :body="$t(data.scope === 'openalex' ? 'recs.noneBodyOpenAlex' : 'recs.noneBody')" />
    <template v-else-if="data">
      <div v-if="data.seed_warnings.length" class="rounded-md border border-warning/40 bg-warning-soft p-3 text-sm" role="note" data-testid="seed-warnings">
        <p class="flex items-center gap-1.5 font-medium"><AlertTriangle class="size-4" aria-hidden="true" />{{ $t('recs.offTopicTitle') }}</p>
        <ul class="mt-1 list-disc pl-5"><li v-for="w in data.seed_warnings" :key="w.paper_id">{{ w.title }} <span class="text-muted">({{ $t('recs.reliability', { p: w.reliability.toFixed(2) }) }})</span></li></ul>
        <p class="mt-1 text-xs text-muted">{{ $t('recs.offTopicBody') }}</p>
      </div>
      <ul class="flex flex-col gap-2" data-testid="rec-list">
        <li v-for="r in data.results" :key="r.paper.id" class="flex items-start gap-3 rounded-lg border border-border bg-surface p-3">
          <div class="min-w-0 flex-1">
            <RouterLink :to="`/app/papers/${r.paper.id}`" class="font-medium leading-snug hover:text-primary" :class="compact && 'text-sm'">{{ r.paper.title }}</RouterLink>
            <p class="mt-0.5 text-xs text-muted">{{ authorLine(r.paper, 2) || $t('common.unknown') }} · {{ r.paper.year ?? $t('common.unknown') }}</p>
            <p v-if="r.reasons.length && data.algorithm.id !== 'text-graph-ppr'" class="mt-1 flex flex-wrap items-center gap-1 text-xs text-muted">{{ $t('recs.shares') }} <Badge v-for="w in r.reasons" :key="w">{{ w }}</Badge></p>
            <ul v-else-if="r.reasons.length" class="mt-1 flex flex-col gap-0.5 text-xs text-muted" data-testid="rec-reasons"><li v-for="w in r.reasons" :key="w">{{ w }}</li></ul>
          </div>
          <SaveToLibrary :paper-id="r.paper.id" :library-item-id="r.paper.library_item_id" />
        </li>
      </ul>
      <p class="text-xs text-muted" data-testid="rec-meta">{{ $t(data.scope === 'openalex' ? 'recs.metaOpenAlex' : 'recs.meta', { n: data.results.length, seeds: data.seeds, id: data.algorithm.id, v: data.algorithm.version }) }}</p>
    </template>
  </div>
</template>
