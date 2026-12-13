<script setup lang="ts">
import PrototypeBadge from './PrototypeBadge.vue'
withDefaults(defineProps<{ title: string; subtitle?: string; prototype?: boolean }>(), { prototype: true })
</script>
<template>
  <div class="flex flex-wrap items-start justify-between gap-3">
    <div class="min-w-0">
      <div class="flex flex-wrap items-center gap-2">
        <h1 class="text-xl font-semibold tracking-tight">{{ title }}</h1>
        <PrototypeBadge v-if="prototype" />
      </div>
      <p v-if="subtitle" class="mt-1 text-sm text-muted">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="flex flex-wrap items-center gap-2"><slot name="actions" /></div>
  </div>
</template>
