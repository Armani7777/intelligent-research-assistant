<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle } from 'reka-ui'
import { Menu, PanelLeftClose, PanelLeftOpen, Search, GraduationCap } from 'lucide-vue-next'
import SidebarNav from './SidebarNav.vue'
import ProjectSelector from './ProjectSelector.vue'
import ThemeSwitcher from './ThemeSwitcher.vue'
import UserMenu from './UserMenu.vue'
import { useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'

const ws = useWorkspaceStore()
const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)
const projectsStore = useProjectsStore()
if (!projectsStore.loaded) projectsStore.refresh().catch(() => {})
const q = ref('')
watch(() => route.fullPath, () => (mobileOpen.value = false))
function submitSearch() {
  if (q.value.trim()) router.push({ path: '/app/discover', query: { q: q.value.trim() } })
}
</script>

<template>
  <a href="#main" class="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[70] focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">{{ $t('app.skip') }}</a>
  <div class="flex h-full">
    <!-- Desktop sidebar -->
    <aside :class="['hidden shrink-0 flex-col border-r border-border bg-surface transition-[width] duration-200 lg:flex', ws.sidebarCollapsed ? 'w-16' : 'w-62']" data-testid="sidebar">
      <div class="flex h-14 items-center gap-2 border-b border-border px-3">
        <GraduationCap class="size-6 shrink-0 text-primary" aria-hidden="true" />
        <span v-if="!ws.sidebarCollapsed" class="truncate font-semibold">{{ $t('app.name') }}</span>
      </div>
      <div v-if="!ws.sidebarCollapsed" class="border-b border-border p-3"><ProjectSelector /></div>
      <SidebarNav :collapsed="ws.sidebarCollapsed" />
      <button type="button" class="m-2 flex h-9 items-center justify-center gap-2 rounded-md text-sm text-muted hover:bg-surface-muted hover:text-fg" :aria-label="ws.sidebarCollapsed ? $t('nav.expand') : $t('nav.collapse')" :aria-expanded="!ws.sidebarCollapsed" @click="ws.toggleSidebar()">
        <PanelLeftOpen v-if="ws.sidebarCollapsed" class="size-4" aria-hidden="true" />
        <PanelLeftClose v-else class="size-4" aria-hidden="true" />
      </button>
    </aside>

    <!-- Mobile drawer -->
    <DialogRoot v-model:open="mobileOpen">
      <DialogPortal>
        <DialogOverlay class="fixed inset-0 z-40 bg-[var(--overlay)] lg:hidden" />
        <DialogContent class="fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-surface shadow-card focus:outline-none lg:hidden">
          <div class="flex h-14 items-center gap-2 border-b border-border px-3">
            <GraduationCap class="size-6 text-primary" aria-hidden="true" />
            <DialogTitle class="font-semibold">{{ $t('app.name') }}</DialogTitle>
          </div>
          <div class="border-b border-border p-3"><ProjectSelector /></div>
          <SidebarNav @navigate="mobileOpen = false" />
        </DialogContent>
      </DialogPortal>
    </DialogRoot>

    <div class="flex min-w-0 flex-1 flex-col">
      <header class="flex h-14 shrink-0 items-center gap-2 border-b border-border bg-surface px-3 lg:px-4">
        <button type="button" class="rounded-md p-2 text-muted hover:bg-surface-muted lg:hidden" :aria-label="$t('nav.openMenu')" data-testid="mobile-menu" @click="mobileOpen = true"><Menu class="size-5" /></button>
        <form role="search" class="relative max-w-xl flex-1" @submit.prevent="submitSearch">
          <Search class="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
          <input v-model="q" type="search" :aria-label="$t('header.searchLabel')" :placeholder="$t('header.search')" class="h-9 w-full rounded-md border border-border bg-canvas pl-8 pr-12 text-sm placeholder:text-muted" />
          <kbd class="pointer-events-none absolute right-2 top-1/2 hidden -translate-y-1/2 rounded border border-border px-1.5 text-[11px] text-muted sm:block">/</kbd>
        </form>
        <div class="ml-auto flex items-center gap-2">
          <ThemeSwitcher />
          <UserMenu />
        </div>
      </header>
      <main id="main" tabindex="-1" class="min-h-0 flex-1 overflow-y-auto focus:outline-none">
        <RouterView v-slot="{ Component }">
          <KeepAlive :include="['DiscoverPage', 'LibraryPage']"><component :is="Component" /></KeepAlive>
        </RouterView>
      </main>
    </div>
  </div>
</template>
