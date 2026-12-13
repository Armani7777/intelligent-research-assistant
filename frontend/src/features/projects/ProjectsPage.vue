<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { FolderPlus, Archive } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { projects } from '@/lib/prototype'
import { toast } from '@/lib/toast'
const route = useRoute()
const router = useRouter()
const tab = computed(() => (route.query.tab === 'archived' ? 'archived' : 'active'))
const list = computed(() => projects.filter((p) => p.status === tab.value))
const archiving = ref<string | null>(null)
const confirmOpen = computed({ get: () => archiving.value !== null, set: (v) => { if (!v) archiving.value = null } })
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('projects.title')"><template #actions><Button size="sm"><FolderPlus />{{ $t('projects.new') }}</Button></template></PageHeader>
    <div role="tablist" class="flex gap-4 border-b border-border">
      <button v-for="t in ['active', 'archived']" :key="t" role="tab" :aria-selected="tab === t" class="-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted aria-selected:border-primary aria-selected:text-primary" @click="router.replace({ query: { tab: t === 'active' ? undefined : t } })">{{ $t(`projects.${t}`) }}</button>
    </div>
    <ul class="grid gap-3 md:grid-cols-2">
      <li v-for="p in list" :key="p.id" class="flex flex-col rounded-lg border border-border bg-surface p-4">
        <div class="flex items-start gap-2">
          <RouterLink :to="`/app/projects/${p.id}`" class="flex-1 font-semibold hover:text-primary">{{ p.title }}</RouterLink>
          <Badge :tone="p.status === 'active' ? 'success' : 'neutral'">{{ $t(`projects.${p.status}`) }}</Badge>
        </div>
        <p class="mt-2 line-clamp-3 text-sm text-muted">{{ p.question }}</p>
        <div class="mt-auto flex items-center pt-4 text-xs text-muted">
          <span>{{ p.paperIds.length }} papers · {{ $t('common.updated') }} {{ p.updatedAt }}</span>
          <Button v-if="p.status === 'active'" variant="ghost" size="sm" class="ml-auto" @click="archiving = p.id"><Archive />{{ $t('projects.archive') }}</Button>
        </div>
      </li>
    </ul>
    <ConfirmDialog v-model:open="confirmOpen" :title="$t('projects.archiveTitle')" :body="$t('projects.archiveBody')" :confirm-label="$t('projects.archive')" @confirm="toast('Archived (prototype, not persisted)', 'success')" />
  </div>
</template>
