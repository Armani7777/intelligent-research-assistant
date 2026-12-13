<script setup lang="ts">
import { AlertTriangle, RotateCw } from 'lucide-vue-next'
import Button from './Button.vue'
defineProps<{ title: string; body?: string; requestId?: string }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div role="alert" class="flex items-start gap-3 rounded-lg border border-error/30 bg-error-soft p-4">
    <AlertTriangle class="mt-0.5 size-5 shrink-0 text-error" aria-hidden="true" />
    <div class="flex-1">
      <p class="font-semibold text-fg">{{ title }}</p>
      <p v-if="body" class="mt-1 text-sm text-muted">{{ body }}</p>
      <p v-if="requestId" class="mt-1 font-mono text-xs text-muted">{{ $t('common.requestId') }}: {{ requestId }}</p>
    </div>
    <Button variant="secondary" size="sm" @click="$emit('retry')"><RotateCw />{{ $t('common.retry') }}</Button>
  </div>
</template>
