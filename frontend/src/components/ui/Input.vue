<script setup lang="ts">
import { cn } from '@/lib/utils'
const model = defineModel<string | number>()
defineProps<{ class?: string }>()
</script>
<template>
  <input v-model="model" :class="cn('h-9 w-full rounded-md border border-border-strong bg-surface px-3 text-sm text-fg placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-0', $props.class)" />
</template>
