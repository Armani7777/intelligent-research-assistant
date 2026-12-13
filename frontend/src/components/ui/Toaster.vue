<script setup lang="ts">
import { CheckCircle2, Info, XCircle } from 'lucide-vue-next'
import { toasts } from '@/lib/toast'
const icons = { neutral: Info, success: CheckCircle2, error: XCircle }
</script>
<template>
  <div aria-live="polite" class="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-80 flex-col gap-2">
    <div v-for="t in toasts" :key="t.id" class="pointer-events-auto flex items-start gap-2 rounded-md border border-border bg-surface p-3 text-sm shadow-card">
      <component :is="icons[t.tone]" class="mt-0.5 size-4 shrink-0" :class="t.tone === 'error' ? 'text-error' : t.tone === 'success' ? 'text-success' : 'text-primary'" aria-hidden="true" />
      <span>{{ t.message }}</span>
    </div>
  </div>
</template>
