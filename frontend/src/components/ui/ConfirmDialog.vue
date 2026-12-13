<script setup lang="ts">
import { AlertDialogRoot, AlertDialogPortal, AlertDialogOverlay, AlertDialogContent, AlertDialogTitle, AlertDialogDescription, AlertDialogCancel, AlertDialogAction } from 'reka-ui'
const open = defineModel<boolean>('open', { default: false })
defineProps<{ title: string; body: string; confirmLabel: string }>()
defineEmits<{ confirm: [] }>()
</script>
<template>
  <AlertDialogRoot v-model:open="open">
    <AlertDialogPortal>
      <AlertDialogOverlay class="fixed inset-0 z-40 bg-[var(--overlay)]" />
      <AlertDialogContent class="fixed left-1/2 top-1/2 z-50 w-[min(92vw,28rem)] -translate-x-1/2 -translate-y-1/2 rounded-lg border border-border bg-surface p-5 shadow-card">
        <AlertDialogTitle class="text-base font-semibold">{{ title }}</AlertDialogTitle>
        <AlertDialogDescription class="mt-2 text-sm text-muted">{{ body }}</AlertDialogDescription>
        <div class="mt-5 flex justify-end gap-2">
          <AlertDialogCancel class="h-9 rounded-md border border-border-strong bg-surface px-4 text-sm font-medium hover:bg-surface-muted">{{ $t('common.cancel') }}</AlertDialogCancel>
          <AlertDialogAction class="h-9 rounded-md bg-primary px-4 text-sm font-medium text-on-primary hover:bg-primary-hover" @click="$emit('confirm')">{{ confirmLabel }}</AlertDialogAction>
        </div>
      </AlertDialogContent>
    </AlertDialogPortal>
  </AlertDialogRoot>
</template>
