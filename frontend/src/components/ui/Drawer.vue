<script setup lang="ts">
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle, DialogDescription, DialogClose } from 'reka-ui'
import { X } from 'lucide-vue-next'
const open = defineModel<boolean>('open', { default: false })
defineProps<{ title: string; description?: string }>()
</script>
<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-[var(--overlay)]" />
      <DialogContent class="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-border bg-surface shadow-card focus:outline-none">
        <div class="flex items-start justify-between gap-3 border-b border-border p-4">
          <div class="min-w-0">
            <DialogTitle class="text-base font-semibold leading-snug">{{ title }}</DialogTitle>
            <DialogDescription v-if="description" class="mt-1 text-sm text-muted">{{ description }}</DialogDescription>
          </div>
          <DialogClose class="rounded-md p-1.5 text-muted hover:bg-surface-muted" :aria-label="$t('common.close')"><X class="size-4" /></DialogClose>
        </div>
        <div class="flex-1 overflow-y-auto p-4"><slot /></div>
        <div v-if="$slots.footer" class="flex justify-end gap-2 border-t border-border p-4"><slot name="footer" /></div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
