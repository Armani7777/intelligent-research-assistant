<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { DropdownMenuRoot, DropdownMenuTrigger, DropdownMenuPortal, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator } from 'reka-ui'
import { LogOut, Settings } from 'lucide-vue-next'
import { useAuthStore } from '@/lib/auth'
const auth = useAuthStore()
const router = useRouter()
const initial = computed(() => (auth.user?.display_name || auth.user?.email || '?').charAt(0).toUpperCase())
async function signOut() {
  await auth.logout()
  router.replace('/login')
}
const item = 'flex cursor-default items-center gap-2 rounded-sm px-2 py-1.5 text-sm outline-none data-[highlighted]:bg-surface-muted'
</script>
<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger class="flex size-8 items-center justify-center rounded-full bg-primary-soft text-xs font-semibold text-primary" :aria-label="$t('header.account')" data-testid="user-menu">{{ initial }}</DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent align="end" :side-offset="6" class="z-50 min-w-56 rounded-md border border-border bg-surface p-1 shadow-card">
        <DropdownMenuLabel class="px-2 py-1.5"><p class="text-sm font-medium">{{ auth.user?.display_name || auth.user?.email }}</p><p v-if="auth.user?.display_name" class="text-xs text-muted">{{ auth.user?.email }}</p></DropdownMenuLabel>
        <DropdownMenuSeparator class="my-1 h-px bg-border" />
        <DropdownMenuItem :class="item" @select="router.push('/app/settings')"><Settings class="size-4" />{{ $t('nav.settings') }}</DropdownMenuItem>
        <DropdownMenuItem :class="item" data-testid="sign-out" @select="signOut"><LogOut class="size-4" />{{ $t('auth.logout') }}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
