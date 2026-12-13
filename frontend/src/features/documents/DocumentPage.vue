<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { Bold, Italic, List, ListOrdered, Heading2, Link2, Undo2, Redo2, Quote, Check, Table2, Sparkles, BookMarked, History } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import PrototypeBadge from '@/components/ui/PrototypeBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { documents, paperById } from '@/lib/prototype'

const route = useRoute()
const doc = computed(() => documents.find((d) => d.id === route.params.id) ?? documents[0]!)
// Citations reference real fixture papers by stable id; bibliography is generated from their metadata.
const cited = ['p01', 'p03', 'p04'].map((id) => paperById(id)!)
function ieee(i: number) {
  const p = cited[i]!
  const a = p.authors.length > 3 ? `${p.authors[0]} et al.` : p.authors.join(', ')
  return `${a}, "${p.title}," arXiv:${p.arxivId}, ${p.year}.`
}
const outline = ['1 Introduction', '2 Related work', '2.1 Dense and sparse retrieval', '2.2 Graph-based recommendation', '3 Method', '4 Evaluation']
const tools = [{ i: Undo2, l: 'Undo' }, { i: Redo2, l: 'Redo' }, { i: Heading2, l: 'Heading' }, { i: Bold, l: 'Bold' }, { i: Italic, l: 'Italic' }, { i: List, l: 'Bulleted list' }, { i: ListOrdered, l: 'Numbered list' }, { i: Table2, l: 'Table' }, { i: Link2, l: 'Link' }]
const tabCls = 'flex-1 border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary'
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <div class="flex flex-wrap items-center gap-2 border-b border-border bg-surface px-3 py-2">
      <h1 class="min-w-0 flex-1 truncate text-sm font-semibold">{{ doc.title }}</h1>
      <PrototypeBadge />
      <span class="flex items-center gap-1 text-xs text-success" role="status"><Check class="size-3.5" />{{ $t('documents.saved') }}</span>
      <Button variant="ghost" size="sm"><History />Versions</Button>
    </div>
    <div class="flex items-center gap-0.5 overflow-x-auto border-b border-border bg-surface px-2 py-1" role="toolbar" aria-label="Formatting">
      <Button v-for="t in tools" :key="t.l" variant="ghost" size="icon-sm" :aria-label="t.l" :title="t.l"><component :is="t.i" /></Button>
      <span class="mx-1 h-5 w-px bg-border" aria-hidden="true" />
      <Button variant="ghost" size="sm"><Quote />{{ $t('documents.insertCitation') }}</Button>
    </div>

    <div class="flex min-h-0 flex-1">
      <nav class="hidden w-56 shrink-0 overflow-y-auto border-r border-border bg-surface p-3 lg:block" :aria-label="$t('documents.outline')">
        <p class="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('documents.outline') }}</p>
        <a v-for="o in outline" :key="o" href="#" class="block truncate rounded px-2 py-1 text-sm hover:bg-surface-muted" :class="o.includes('.') && 'pl-5 text-muted'">{{ o }}</a>
      </nav>

      <div class="min-w-0 flex-1 overflow-y-auto bg-canvas p-4 md:p-8">
        <article class="mx-auto max-w-[760px] rounded-md border border-border bg-surface px-6 py-8 md:px-14 md:py-12" aria-label="Document body">
          <p class="mb-6 rounded border border-dashed border-warning/60 bg-warning-soft p-2 text-xs">{{ $t('documents.editorPlaceholder') }}</p>
          <h2 class="font-serif text-2xl font-semibold">2 Related work</h2>
          <h3 class="mt-6 font-serif text-lg font-semibold">2.1 Dense and sparse retrieval</h3>
          <p class="mt-3 font-serif text-[16px] leading-[1.75]">
            Plan-guided retrieval over semi-structured data combines graph traversal with adaptive score fusion
            <button class="rounded bg-primary-soft px-1 font-sans text-sm text-primary" aria-label="Citation 1">[1]</button>.
            Multi-vector retrievers usually cluster token embeddings; single-stage sparse coding removes this step
            <button class="rounded bg-primary-soft px-1 font-sans text-sm text-primary" aria-label="Citation 2">[2]</button>,
            while uncertainty estimates help decide when retrieved evidence is reliable enough for generation
            <button class="rounded bg-primary-soft px-1 font-sans text-sm text-primary" aria-label="Citation 3">[3]</button>.
          </p>
          <h3 class="mt-6 font-serif text-lg font-semibold">2.2 Graph-based recommendation</h3>
          <p class="mt-3 font-serif text-[16px] leading-[1.75] text-muted">Write here…</p>
          <h2 class="mt-10 font-serif text-xl font-semibold">{{ $t('documents.bibliography') }}</h2>
          <ol class="mt-3 list-none space-y-2 font-serif text-[14px] leading-relaxed">
            <li v-for="(p, i) in cited" :key="p.id" class="grid grid-cols-[2rem_1fr]"><span>[{{ i + 1 }}]</span><span>{{ ieee(i) }}</span></li>
          </ol>
        </article>
      </div>

      <aside class="hidden w-80 shrink-0 flex-col border-l border-border bg-surface xl:flex">
        <TabsRoot default-value="sources" class="flex min-h-0 flex-1 flex-col">
          <TabsList class="flex border-b border-border">
            <TabsTrigger value="sources" :class="tabCls"><span class="inline-flex items-center gap-1.5"><BookMarked class="size-4" />{{ $t('documents.sources') }}</span></TabsTrigger>
            <TabsTrigger value="ai" :class="tabCls"><span class="inline-flex items-center gap-1.5"><Sparkles class="size-4" />{{ $t('documents.ai') }}</span></TabsTrigger>
          </TabsList>
          <TabsContent value="sources" class="flex-1 overflow-y-auto p-3">
            <ul class="space-y-2">
              <li v-for="(p, i) in cited" :key="p.id" class="rounded-md border border-border p-3 text-sm">
                <p class="text-xs font-medium text-primary">[{{ i + 1 }}] cited 1×</p>
                <p class="mt-1 line-clamp-2 font-medium">{{ p.title }}</p>
                <p class="mt-1 text-xs text-muted">{{ p.authors[0] }} · {{ p.year }}</p>
              </li>
            </ul>
          </TabsContent>
          <TabsContent value="ai" class="flex-1 overflow-y-auto p-3">
            <EmptyState :icon="Sparkles" :title="$t('settings.notConfigured')" :body="$t('documents.aiDisabled')" />
          </TabsContent>
        </TabsRoot>
      </aside>
    </div>
  </div>
</template>
