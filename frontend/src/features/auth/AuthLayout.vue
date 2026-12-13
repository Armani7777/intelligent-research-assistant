<script setup lang="ts">
import { GraduationCap } from 'lucide-vue-next'
defineProps<{ title: string }>()
</script>
<template>
  <main class="flex min-h-full items-center justify-center bg-canvas p-4">
    <div class="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-card">
      <div class="mb-6 flex items-center gap-2"><GraduationCap class="size-6 text-primary" aria-hidden="true" /><span class="font-semibold">{{ $t('app.name') }}</span></div>
      <h1 class="text-lg font-semibold">{{ title }}</h1>
      <slot />
    </div>
  </main>
</template>
