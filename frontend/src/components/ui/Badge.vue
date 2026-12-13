<script setup lang="ts">
import { cn } from '@/lib/utils'
type Tone = 'neutral' | 'primary' | 'success' | 'warning' | 'error'
const props = withDefaults(defineProps<{ tone?: Tone; class?: string }>(), { tone: 'neutral' })
const tones: Record<Tone, string> = {
  neutral: 'bg-surface-muted text-muted border-border',
  primary: 'bg-primary-soft text-primary border-transparent',
  success: 'bg-success-soft text-success border-transparent',
  warning: 'bg-warning-soft text-warning border-transparent',
  error: 'bg-error-soft text-error border-transparent',
}
</script>
<template>
  <span :class="cn('inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-xs font-medium leading-4 [&_svg]:size-3', tones[props.tone], props.class)"><slot /></span>
</template>
