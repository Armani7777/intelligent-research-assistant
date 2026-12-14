<script setup lang="ts">
import { AlertTriangle, CheckCircle2, Loader2, ScanLine } from 'lucide-vue-next'
import Badge from '@/components/ui/Badge.vue'
import type { PaperFile } from '@/lib/files'
defineProps<{ status: PaperFile['status'] }>()
</script>
<template>
  <Badge v-if="status === 'ready'" tone="success" data-testid="file-status"><CheckCircle2 />{{ $t('reader.status.ready') }}</Badge>
  <Badge v-else-if="status === 'no_text'" tone="warning" data-testid="file-status"><ScanLine />{{ $t('reader.status.no_text') }}</Badge>
  <Badge v-else-if="status === 'failed'" tone="error" data-testid="file-status"><AlertTriangle />{{ $t('reader.status.failed') }}</Badge>
  <Badge v-else tone="primary" data-testid="file-status"><Loader2 class="animate-spin" />{{ $t(`reader.status.${status}`) }}</Badge>
</template>
