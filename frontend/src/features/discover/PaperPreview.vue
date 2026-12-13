<script setup lang="ts">
import { ExternalLink, FileText } from 'lucide-vue-next'
import Drawer from '@/components/ui/Drawer.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import type { PaperSummary } from '@/lib/papers'
import SaveToLibrary from '@/features/library/SaveToLibrary.vue'
const open = defineModel<boolean>('open', { default: false })
defineProps<{ paper: PaperSummary | null }>()
defineEmits<{ saved: [itemId: string] }>()
</script>
<template>
  <Drawer v-if="paper" v-model:open="open" :title="paper.title" :description="paper.authors.join(', ') + (paper.authors_total > paper.authors.length ? ` +${paper.authors_total - paper.authors.length}` : '')">
    <dl class="grid grid-cols-[8rem_1fr] gap-x-4 gap-y-2 text-sm">
      <dt class="text-muted">{{ $t('common.year') }}</dt><dd :class="!paper.year && 'italic text-muted'">{{ paper.year ?? $t('common.unknown') }}</dd>
      <dt class="text-muted">{{ $t('paper.venue') }}</dt><dd :class="!paper.venue && 'italic text-muted'">{{ paper.venue ?? $t('common.unknown') }}</dd>
      <dt class="text-muted">{{ $t('paper.doi') }}</dt><dd :class="!paper.doi && 'italic text-muted'">{{ paper.doi ?? $t('common.unknown') }}</dd>
      <dt class="text-muted">{{ $t('paper.citedBy') }}</dt><dd :class="paper.cited_by_count === null && 'italic text-muted'">{{ paper.cited_by_count ?? $t('common.unknown') }}</dd>
      <dt class="text-muted">{{ $t('paper.provenance') }}</dt><dd class="flex gap-1"><Badge v-for="s in paper.sources" :key="s">{{ s }}</Badge></dd>
    </dl>
    <h3 class="mt-5 text-sm font-semibold">{{ $t('discover.abstract') }}</h3>
    <p class="mt-2 font-serif text-[15px] leading-relaxed" :class="!paper.abstract && 'italic text-muted'">{{ paper.abstract ?? $t('discover.noAbstract') }}</p>
    <template #footer>
      <SaveToLibrary :paper-id="paper.id" :library-item-id="paper.library_item_id" size="md" @saved="(id) => $emit('saved', id)" />
      <Button v-if="paper.oa_url" as="a" variant="secondary" :href="paper.oa_url" target="_blank" rel="noopener noreferrer"><ExternalLink />{{ $t('paper.openAccessLink') }}</Button>
      <Button as="RouterLink" :to="`/app/papers/${paper.id}`"><FileText />{{ $t('paper.details') }}</Button>
    </template>
  </Drawer>
</template>
