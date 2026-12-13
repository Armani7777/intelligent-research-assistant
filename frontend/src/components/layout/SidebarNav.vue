<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { navItems, futureItems, settingsItem, type NavItem } from './nav'
import { useWorkspaceStore } from '@/lib/workspace'
import { cn } from '@/lib/utils'

const props = defineProps<{ collapsed?: boolean }>()
defineEmits<{ navigate: [] }>()
const route = useRoute()
const ws = useWorkspaceStore()
const isActive = (i: NavItem) => route.path.startsWith(i.match)
const linkClass = (i: NavItem) => cn(
  'flex h-9 items-center gap-3 rounded-md px-2.5 text-sm font-medium transition-colors duration-150',
  isActive(i) ? 'bg-primary-soft text-primary' : 'text-muted hover:bg-surface-muted hover:text-fg',
  props.collapsed && 'justify-center px-0',
)
const groups = computed(() => [navItems, ws.showFuture ? futureItems : []])
</script>

<template>
  <nav :aria-label="$t('nav.main')" class="flex flex-1 flex-col gap-1 overflow-y-auto p-2">
    <template v-for="(group, gi) in groups" :key="gi">
      <p v-if="gi === 1 && group.length && !collapsed" class="mt-4 px-2.5 pb-1 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('nav.future') }}</p>
      <RouterLink v-for="item in group" :key="item.key" :to="item.to" :class="linkClass(item)" :aria-current="isActive(item) ? 'page' : undefined" :title="collapsed ? $t(`nav.${item.key}`) : undefined" @click="$emit('navigate')">
        <component :is="item.icon" class="size-4 shrink-0" aria-hidden="true" />
        <span :class="collapsed ? 'sr-only' : ''">{{ $t(`nav.${item.key}`) }}</span>
      </RouterLink>
    </template>
    <div class="mt-auto pt-2">
      <RouterLink :to="settingsItem.to" :class="linkClass(settingsItem)" :title="collapsed ? $t('nav.settings') : undefined" @click="$emit('navigate')">
        <component :is="settingsItem.icon" class="size-4 shrink-0" aria-hidden="true" />
        <span :class="collapsed ? 'sr-only' : ''">{{ $t('nav.settings') }}</span>
      </RouterLink>
    </div>
  </nav>
</template>
