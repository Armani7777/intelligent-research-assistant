<script setup lang="ts">
import { BookmarkPlus, ExternalLink, Quote, FileText } from 'lucide-vue-next'
import Drawer from '@/components/ui/Drawer.vue'
import Button from '@/components/ui/Button.vue'
import PaperMeta from '@/features/papers/PaperMeta.vue'
import type { Paper } from '@/lib/prototype'
import { toast } from '@/lib/toast'
const open = defineModel<boolean>('open', { default: false })
defineProps<{ paper: Paper | null }>()
</script>
<template>
  <Drawer v-if="paper" v-model:open="open" :title="paper.title" :description="paper.authors.join(', ')">
    <PaperMeta :paper="paper" />
    <template #footer>
      <Button as="a" variant="secondary" :href="paper.absUrl" target="_blank" rel="noopener"><ExternalLink />arXiv</Button>
      <Button variant="secondary" @click="toast('Citation copied (prototype)')"><Quote />{{ $t('common.cite') }}</Button>
      <Button as="RouterLink" variant="secondary" :to="`/app/papers/${paper.id}`"><FileText />{{ $t('paper.details') }}</Button>
      <Button @click="toast($t('common.saved') + ' (prototype)', 'success')"><BookmarkPlus />{{ $t('paper.save') }}</Button>
    </template>
  </Drawer>
</template>
