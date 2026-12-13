<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import { notes, paperById, projects } from '@/lib/prototype'
</script>
<template>
  <div class="mx-auto flex max-w-4xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('notes.title')" />
    <ul class="space-y-2">
      <li v-for="n in notes" :key="n.id" class="rounded-lg border border-border bg-surface p-4">
        <p class="text-sm">{{ n.body }}</p>
        <p class="mt-2 text-xs text-muted">
          {{ projects.find((p) => p.id === n.projectId)?.title ?? '—' }}
          <template v-if="n.paperId"> · <RouterLink :to="`/app/papers/${n.paperId}`" class="text-primary hover:underline">{{ paperById(n.paperId)?.title }}</RouterLink></template>
          · {{ n.updatedAt }}
        </p>
      </li>
    </ul>
  </div>
</template>
