<script setup lang="ts">
import { ref, watch } from 'vue'
import { Loader2, Sparkles } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SaveToLibrary from '@/features/library/SaveToLibrary.vue'
import { recommend, type RecommendationResponse } from '@/lib/algorithms'
import { authorLine } from '@/lib/papers'
import { ApiError } from '@/lib/api/client'

/** Seed-based recommendations from the local corpus. Seeds are either library items or a project's papers. */
const props = withDefaults(defineProps<{ seedItemIds?: string[]; projectId?: string; k?: number; compact?: boolean }>(), { seedItemIds: () => [], projectId: undefined, k: 20, compact: false })
const data = ref<RecommendationResponse | null>(null)
const busy = ref(false)
const error = ref('')
watch(() => [props.projectId, props.seedItemIds.join()], () => { data.value = null; error.value = '' })
async function run() {
  busy.value = true
  error.value = ''
  try {
    data.value = await recommend(props.projectId ? { project_id: props.projectId, k: props.k } : { seed_item_ids: props.seedItemIds, k: props.k })
  } catch (e) {
    error.value = e instanceof ApiError ? (Object.values(e.body.fields)[0]?.[0] ?? e.body.message) : String(e)
  } finally { busy.value = false }
}
</script>
<template>
  <div class="flex flex-col gap-3" data-testid="recommendations">
    <div class="flex flex-wrap items-center gap-2">
      <Button :size="compact ? 'sm' : 'md'" :variant="data ? 'secondary' : 'primary'" :disabled="busy" data-testid="run-recommendations" @click="run"><Loader2 v-if="busy" class="animate-spin" /><Sparkles v-else />{{ data ? $t('recs.refresh') : $t('recs.find') }}</Button>
      <p v-if="!compact" class="text-xs text-muted">{{ $t('recs.how') }}</p>
    </div>
    <p v-if="error" class="text-sm text-error" role="alert">{{ error }}</p>
    <EmptyState v-else-if="data && !data.results.length" :title="$t('recs.none')" :body="$t('recs.noneBody')" />
    <template v-else-if="data">
      <ul class="flex flex-col gap-2" data-testid="rec-list">
        <li v-for="r in data.results" :key="r.paper.id" class="flex items-start gap-3 rounded-lg border border-border bg-surface p-3">
          <div class="min-w-0 flex-1">
            <RouterLink :to="`/app/papers/${r.paper.id}`" class="font-medium leading-snug hover:text-primary" :class="compact && 'text-sm'">{{ r.paper.title }}</RouterLink>
            <p class="mt-0.5 text-xs text-muted">{{ authorLine(r.paper, 2) || $t('common.unknown') }} · {{ r.paper.year ?? $t('common.unknown') }}</p>
            <p v-if="r.reasons.length" class="mt-1 flex flex-wrap items-center gap-1 text-xs text-muted">{{ $t('recs.shares') }} <Badge v-for="w in r.reasons" :key="w">{{ w }}</Badge></p>
          </div>
          <SaveToLibrary :paper-id="r.paper.id" :library-item-id="r.paper.library_item_id" />
        </li>
      </ul>
      <p class="text-xs text-muted" data-testid="rec-meta">{{ $t('recs.meta', { n: data.results.length, seeds: data.seeds, id: data.algorithm.id, v: data.algorithm.version }) }}</p>
    </template>
  </div>
</template>
