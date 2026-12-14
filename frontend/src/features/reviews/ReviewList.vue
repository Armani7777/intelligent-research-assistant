<script setup lang="ts">
import { ref, watch } from 'vue'
import { Plus, Table2 } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { addEntries, createReview, listReviews, type Review } from '@/lib/reviews'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'

const props = defineProps<{ projectId?: string; archived?: boolean }>()
const router = useRouter()
const projects = useProjectsStore()
const reviews = ref<Review[] | null>(null)
const adding = ref(false)
const title = ref('')
const question = ref('')
const project = ref('')
const busy = ref(false)

async function load() {
  reviews.value = null
  try { reviews.value = await listReviews(props.projectId) } catch (e) { reviews.value = []; toast(String(e), 'error') }
}
watch(() => props.projectId, load, { immediate: true })
watch(adding, (a) => {
  if (!a) return
  title.value = ''
  question.value = ''
  project.value = props.projectId ?? projects.active[0]?.id ?? ''
  if (!props.projectId) void projects.refresh()
})
async function create() {
  const pid = props.projectId ?? project.value
  if (!title.value.trim() || !pid) return
  busy.value = true
  try {
    const r = await createReview(pid, { title: title.value.trim(), question: question.value.trim() })
    await addEntries(r.id, { from_project: true })
    await router.push(`/app/reviews/${r.id}`)
  } catch (e) { toast(String(e), 'error') } finally { busy.value = false }
}
</script>
<template>
  <div class="flex flex-col gap-3">
    <div class="flex justify-end"><Button v-if="!adding && !archived" size="sm" @click="adding = true"><Plus />{{ $t('reviews.new') }}</Button></div>
    <form v-if="adding" class="flex flex-col gap-3 rounded-lg border border-primary/40 bg-surface p-4" @submit.prevent="create">
      <div class="flex flex-wrap items-end gap-2">
        <label class="flex min-w-56 flex-1 flex-col gap-1 text-sm font-medium">{{ $t('reviews.reviewTitle') }}<Input v-model="title" maxlength="200" required autofocus /></label>
        <label v-if="!projectId" class="flex flex-col gap-1 text-sm font-medium">{{ $t('common.project') }}<Select v-model="project" :options="projects.active.map((p) => ({ value: p.id, label: p.title }))" class="min-w-48" /></label>
      </div>
      <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('reviews.question') }}<Input v-model="question" maxlength="2000" /></label>
      <p class="text-xs text-muted">{{ $t('reviews.createHint') }}</p>
      <div class="flex gap-2"><Button type="submit" :disabled="busy || !title.trim() || !(projectId ?? project)">{{ $t('reviews.create') }}</Button><Button variant="ghost" @click="adding = false">{{ $t('common.cancel') }}</Button></div>
    </form>
    <Skeleton v-if="reviews === null" class="h-16 w-full" />
    <EmptyState v-else-if="!reviews.length && !adding" :icon="Table2" :title="$t('reviews.empty')" :body="$t('reviews.emptyBody')" />
    <ul v-else class="flex flex-col divide-y divide-border rounded-lg border border-border bg-surface">
      <li v-for="r in reviews" :key="r.id" class="flex items-center gap-3 p-3">
        <Table2 class="size-5 shrink-0 text-muted" aria-hidden="true" />
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/app/reviews/${r.id}`" class="block truncate font-medium hover:text-primary">{{ r.title }}</RouterLink>
          <p class="truncate text-xs text-muted"><template v-if="!projectId">{{ r.project.title }} · </template>{{ $t('reviews.countsLine', { total: r.counts.total, included: r.counts.included, excluded: r.counts.excluded, pending: r.counts.pending }) }}</p>
        </div>
      </li>
    </ul>
  </div>
</template>
