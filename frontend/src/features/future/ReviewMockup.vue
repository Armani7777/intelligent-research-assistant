<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import Badge from '@/components/ui/Badge.vue'
import { papers } from '@/lib/prototype'
const rows = papers.slice(0, 6)
</script>
<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('future.review')" :subtitle="$t('future.note')"><template #actions><Badge tone="primary">{{ $t('future.badge') }}</Badge></template></PageHeader>
    <div class="overflow-x-auto rounded-lg border border-border bg-surface">
      <table class="w-full min-w-[900px] text-sm">
        <thead class="bg-surface-muted text-left text-xs text-muted"><tr><th class="px-3 py-2">Paper</th><th class="px-3 py-2">Screening</th><th class="px-3 py-2">Dataset</th><th class="px-3 py-2">Metric</th><th class="px-3 py-2">Main finding</th></tr></thead>
        <tbody class="divide-y divide-border">
          <tr v-for="(p, i) in rows" :key="p.id">
            <td class="max-w-xs px-3 py-2 font-medium"><span class="line-clamp-2">{{ p.title }}</span></td>
            <td class="px-3 py-2"><Badge :tone="i % 3 === 2 ? 'error' : 'success'">{{ i % 3 === 2 ? 'Excluded: off-topic' : 'Included' }}</Badge></td>
            <td class="px-3 py-2"><Badge tone="warning">Suggested</Badge> <span class="text-muted">—</span></td>
            <td class="px-3 py-2 italic text-muted">empty</td>
            <td class="px-3 py-2 italic text-muted">empty</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="text-xs text-muted">Machine-suggested cells (amber) stay unverified until a person confirms them against the linked source snippet.</p>
  </div>
</template>
