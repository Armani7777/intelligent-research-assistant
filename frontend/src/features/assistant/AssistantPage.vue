<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Info } from 'lucide-vue-next'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import PageHeader from '@/components/ui/PageHeader.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { getStatus, usd, type AssistantStatus } from '@/lib/assistant'
import AskPanel from './AskPanel.vue'
import PassageSearch from './PassageSearch.vue'

defineOptions({ name: 'AssistantPage' })
const route = useRoute()
const router = useRouter()
const status = ref<AssistantStatus | null>(null)
const failed = ref(false)
onMounted(async () => { try { status.value = await getStatus() } catch { failed.value = true } })
// Passage search works without AI, so it is the default tab until AI answers are switched on.
const tab = computed({
  get: () => (typeof route.query.tab === 'string' ? route.query.tab : route.query.q || !status.value?.configured ? 'passages' : 'ask'),
  set: (v: string) => void router.replace({ query: { ...route.query, tab: v } }),
})
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('assistant.title')" :subtitle="$t('assistant.subtitle')" :prototype="false" />
    <div class="flex items-start gap-2 rounded-md border border-border bg-surface-muted p-3 text-sm" role="note" data-testid="assistant-status">
      <Info class="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
      <p v-if="failed">{{ $t('ask.statusFailed') }}</p>
      <p v-else-if="status && !status.configured"><strong class="font-medium">{{ $t('assistant.notConfigured') }}</strong> {{ $t('assistant.notConfiguredBody') }}</p>
      <p v-else-if="status"><strong class="font-medium">{{ $t('ask.onTitle', { model: status.model }) }}</strong> {{ $t('ask.onBody', { spent: usd(status.budget.spent_usd), cap: usd(status.budget.cap_usd) }) }}</p>
      <Skeleton v-else class="h-5 w-64" />
    </div>
    <TabsRoot v-model="tab" class="flex flex-col gap-4">
      <TabsList class="flex gap-4 border-b border-border" :aria-label="$t('assistant.title')">
        <TabsTrigger v-for="t in ['ask', 'passages']" :key="t" :value="t" class="-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary">{{ $t(`ask.tab_${t}`) }}</TabsTrigger>
      </TabsList>
      <TabsContent value="ask"><AskPanel v-if="status" :status="status" @status="status = $event" /></TabsContent>
      <TabsContent value="passages"><PassageSearch /></TabsContent>
    </TabsRoot>
  </div>
</template>
