<script setup lang="ts">
import type { Paper } from '@/lib/prototype'
defineProps<{ paper: Paper; full?: boolean }>()
</script>
<template>
  <dl class="grid grid-cols-[8rem_1fr] gap-x-4 gap-y-2 text-sm">
    <dt class="text-muted">{{ $t('paper.published') }}</dt><dd>{{ paper.published }}</dd>
    <dt class="text-muted">{{ $t('paper.venue') }}</dt><dd :class="!paper.venue && 'italic text-muted'">{{ paper.venue ?? $t('common.unknown') + ' (arXiv preprint)' }}</dd>
    <dt class="text-muted">{{ $t('paper.doi') }}</dt><dd :class="!paper.doi && 'italic text-muted'">{{ paper.doi ?? $t('common.unknown') }}</dd>
    <dt class="text-muted">arXiv</dt><dd><a :href="paper.absUrl" target="_blank" rel="noopener" class="text-primary hover:underline">{{ paper.arxivId }}</a></dd>
    <dt class="text-muted">{{ $t('paper.categories') }}</dt><dd>{{ paper.categories.join(', ') }}</dd>
    <dt class="text-muted">{{ $t('paper.citedBy') }}</dt><dd :class="paper.citedBy === null && 'italic text-muted'">{{ paper.citedBy ?? $t('common.unknown') }}</dd>
    <dt class="text-muted">{{ $t('paper.provenance') }}</dt><dd>{{ paper.source }}</dd>
  </dl>
  <h3 class="mt-5 text-sm font-semibold">{{ $t('discover.abstract') }}</h3>
  <p class="mt-2 font-serif text-[15px] leading-relaxed" :class="!paper.abstract && 'italic text-muted'">{{ paper.abstract ?? $t('discover.noAbstract') }}</p>
</template>
