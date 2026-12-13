<script setup lang="ts">
import type { Paper } from '@/lib/prototype'
import { shortAuthors } from '@/lib/utils'
import Badge from '@/components/ui/Badge.vue'
defineProps<{ paper: Paper; compact?: boolean }>()
</script>
<template>
  <div class="min-w-0">
    <RouterLink :to="`/app/papers/${paper.id}`" class="line-clamp-2 font-medium leading-snug text-fg hover:text-primary">{{ paper.title }}</RouterLink>
    <p class="mt-0.5 truncate text-xs text-muted">
      {{ shortAuthors(paper.authors) }} · {{ paper.year }} · <span>{{ paper.venue ?? 'arXiv preprint' }}</span>
    </p>
    <div v-if="!compact" class="mt-1.5 flex flex-wrap gap-1">
      <Badge tone="primary">{{ paper.primaryCategory }}</Badge>
      <Badge tone="success">Open access</Badge>
    </div>
  </div>
</template>
