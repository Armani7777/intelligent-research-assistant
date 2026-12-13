<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import Badge from '@/components/ui/Badge.vue'
import ThemeSwitcher from '@/components/layout/ThemeSwitcher.vue'
import { useWorkspaceStore } from '@/lib/workspace'
const ws = useWorkspaceStore()
function toggleFuture(e: Event) { ws.showFuture = (e.target as HTMLInputElement).checked; localStorage.setItem('ira.future', ws.showFuture ? '1' : '0') }
</script>
<template>
  <div class="mx-auto flex max-w-3xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('settings.title')" />
    <section class="rounded-lg border border-border bg-surface p-4">
      <h2 class="font-semibold">{{ $t('settings.appearance') }}</h2>
      <div class="mt-3 flex items-center justify-between gap-3 text-sm"><span>{{ $t('header.theme') }}</span><ThemeSwitcher /></div>
      <label class="mt-3 flex items-center justify-between gap-3 text-sm">Show future (V1) screen mockups<input type="checkbox" class="size-4 accent-[var(--primary)]" :checked="ws.showFuture" @change="toggleFuture" /></label>
    </section>
    <section class="rounded-lg border border-border bg-surface p-4">
      <h2 class="font-semibold">{{ $t('settings.providers') }}</h2>
      <dl class="mt-3 grid grid-cols-[1fr_auto] gap-y-2 text-sm">
        <dt>OpenAlex</dt><dd><Badge tone="warning">API key not set</Badge></dd>
        <dt>Crossref</dt><dd><Badge>Public pool</Badge></dd>
        <dt>arXiv</dt><dd><Badge>1 request / 3 s</Badge></dd>
      </dl>
    </section>
    <section class="rounded-lg border border-border bg-surface p-4">
      <h2 class="font-semibold">{{ $t('settings.ai') }}</h2>
      <p class="mt-2 text-sm text-muted">{{ $t('settings.notConfigured') }}. Search, library, reading and writing work without AI.</p>
    </section>
  </div>
</template>
