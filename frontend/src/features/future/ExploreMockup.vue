<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import Badge from '@/components/ui/Badge.vue'
import { papers } from '@/lib/prototype'
const nodes = papers.slice(0, 9).map((p, i) => {
  const a = (i / 8) * Math.PI * 2
  return i === 0 ? { p, x: 300, y: 200, seed: true } : { p, x: 300 + Math.cos(a) * 170, y: 200 + Math.sin(a) * 130, seed: false }
})
</script>
<template>
  <div class="mx-auto flex max-w-6xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('future.explore')" :subtitle="$t('future.note')"><template #actions><Badge tone="primary">{{ $t('future.badge') }}</Badge></template></PageHeader>
    <div class="grid gap-4 lg:grid-cols-3">
      <figure class="rounded-lg border border-border bg-surface p-3 lg:col-span-2">
        <svg viewBox="0 0 600 400" class="w-full" role="img" aria-label="Mockup: citation map around one seed paper">
          <g v-for="(n, i) in nodes.slice(1)" :key="n.p.id">
            <line :x1="300" :y1="200" :x2="n.x" :y2="n.y" :stroke="i % 3 === 0 ? 'var(--text-muted)' : 'var(--primary)'" :stroke-dasharray="i % 3 === 0 ? '4 4' : undefined" stroke-width="1.5" />
          </g>
          <g v-for="n in nodes" :key="'n' + n.p.id">
            <circle :cx="n.x" :cy="n.y" :r="n.seed ? 16 : 10" :fill="n.seed ? 'var(--primary)' : 'var(--surface)'" stroke="var(--primary)" stroke-width="2" />
          </g>
        </svg>
        <figcaption class="mt-2 flex gap-4 text-xs text-muted"><span>── citation edge (provider)</span><span>- - similarity edge (model)</span></figcaption>
      </figure>
      <ul class="divide-y divide-border rounded-lg border border-border bg-surface text-sm">
        <li v-for="n in nodes" :key="'l' + n.p.id" class="p-3"><span class="line-clamp-2">{{ n.p.title }}</span><span v-if="n.seed" class="text-xs text-primary">Seed</span></li>
      </ul>
    </div>
  </div>
</template>
