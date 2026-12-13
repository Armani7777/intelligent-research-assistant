<script setup lang="ts">
import { Monitor, Moon, Sun } from 'lucide-vue-next'
import { useThemeStore, type ThemeMode } from '@/lib/theme'
const theme = useThemeStore()
const modes: { mode: ThemeMode; icon: typeof Sun }[] = [{ mode: 'light', icon: Sun }, { mode: 'dark', icon: Moon }, { mode: 'system', icon: Monitor }]
</script>
<template>
  <div role="radiogroup" :aria-label="$t('header.theme')" class="inline-flex rounded-md border border-border bg-surface p-0.5">
    <button v-for="m in modes" :key="m.mode" type="button" role="radio" :aria-checked="theme.mode === m.mode" :aria-label="$t(`header.${m.mode}`)" :title="$t(`header.${m.mode}`)" :data-testid="`theme-${m.mode}`"
      class="rounded-sm p-1.5 text-muted hover:text-fg aria-checked:bg-primary-soft aria-checked:text-primary" @click="theme.setMode(m.mode)">
      <component :is="m.icon" class="size-4" aria-hidden="true" />
    </button>
  </div>
</template>
