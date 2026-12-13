<script setup lang="ts">
import type { Component } from 'vue'
defineProps<{ icon?: Component; title: string; body?: string }>()
</script>
<template>
  <div class="flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-border-strong px-6 py-12 text-center">
    <component :is="icon" v-if="icon" class="size-8 text-muted" aria-hidden="true" />
    <h2 class="text-base font-semibold">{{ title }}</h2>
    <p v-if="body" class="max-w-md text-sm text-muted">{{ body }}</p>
    <div v-if="$slots.default" class="mt-2 flex flex-wrap justify-center gap-2"><slot /></div>
  </div>
</template>
