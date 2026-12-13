<script setup lang="ts">
import { cn } from '@/lib/utils'
const model = defineModel<string>()
defineProps<{ options: { value: string; label: string }[]; class?: string }>()
</script>
<template>
  <select v-model="model" :class="cn('h-9 rounded-md border border-border-strong bg-surface px-2 text-sm text-fg', $props.class)">
    <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
  </select>
</template>
