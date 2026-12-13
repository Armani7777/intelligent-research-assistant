<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { SplitterGroup, SplitterPanel, SplitterResizeHandle, TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { ChevronLeft, ChevronRight, Minus, Plus, Search, Highlighter, MessageSquare, NotebookPen, CheckCircle2, Bot } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import PrototypeBadge from '@/components/ui/PrototypeBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { notes, paperById } from '@/lib/prototype'

const route = useRoute()
const paper = computed(() => paperById(String(route.params.assetId)) ?? paperById('p01')!)
const page = ref(1)
const total = 14
const zoom = ref(100)
const mobilePane = ref<'doc' | 'outline' | 'side'>('doc')
const paperNotes = computed(() => notes.filter((n) => n.paperId === paper.value.id))
const outline = ['Abstract', '1 Introduction', '2 Related work', '3 Method', '3.1 Plan generation', '3.2 Adaptive fusion', '4 Experiments', '5 Conclusion', 'References']
const firstSentence = computed(() => (paper.value.abstract ?? '').split('. ')[0] + '.')
const rest = computed(() => (paper.value.abstract ?? '').split('. ').slice(1).join('. '))
const tabCls = 'flex-1 border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary'
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <!-- Toolbar -->
    <div class="flex flex-wrap items-center gap-2 border-b border-border bg-surface px-3 py-2">
      <h1 class="min-w-0 flex-1 truncate text-sm font-semibold" :title="paper.title">{{ paper.title }}</h1>
      <PrototypeBadge />
      <Badge tone="success"><CheckCircle2 />{{ $t('reader.processing') }}: {{ $t('reader.ready') }}</Badge>
      <div class="flex items-center gap-1" role="group" :aria-label="$t('reader.page', { n: page, total })">
        <Button variant="ghost" size="icon-sm" aria-label="Previous page" :disabled="page <= 1" @click="page--"><ChevronLeft /></Button>
        <span class="text-xs tabular-nums text-muted">{{ $t('reader.page', { n: page, total }) }}</span>
        <Button variant="ghost" size="icon-sm" aria-label="Next page" :disabled="page >= total" @click="page++"><ChevronRight /></Button>
      </div>
      <div class="flex items-center gap-1" role="group" :aria-label="$t('reader.zoom')">
        <Button variant="ghost" size="icon-sm" aria-label="Zoom out" @click="zoom = Math.max(50, zoom - 10)"><Minus /></Button>
        <span class="w-10 text-center text-xs tabular-nums">{{ zoom }}%</span>
        <Button variant="ghost" size="icon-sm" aria-label="Zoom in" @click="zoom = Math.min(200, zoom + 10)"><Plus /></Button>
      </div>
      <Button variant="ghost" size="icon-sm" :aria-label="$t('reader.find')"><Search /></Button>
    </div>
    <div class="flex border-b border-border bg-surface lg:hidden" role="tablist">
      <button v-for="p in (['outline', 'doc', 'side'] as const)" :key="p" role="tab" :aria-selected="mobilePane === p" class="flex-1 py-2 text-sm text-muted aria-selected:font-medium aria-selected:text-primary" @click="mobilePane = p">{{ p === 'doc' ? 'PDF' : p === 'outline' ? $t('reader.outline') : $t('reader.notes') }}</button>
    </div>

    <SplitterGroup direction="horizontal" auto-save-id="reader-panes" class="min-h-0 flex-1">
      <SplitterPanel :default-size="18" :min-size="12" :class="['max-lg:!flex-[1_1_0%] overflow-y-auto border-r border-border bg-surface p-3', mobilePane === 'outline' ? 'block' : 'hidden lg:block']">
        <p class="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('reader.outline') }}</p>
        <ul class="text-sm">
          <li v-for="(o, i) in outline" :key="o"><button class="w-full truncate rounded px-2 py-1 text-left hover:bg-surface-muted" :class="o.startsWith('3.') && 'pl-5'" @click="page = Math.min(total, i + 1)">{{ o }}</button></li>
        </ul>
      </SplitterPanel>
      <SplitterResizeHandle class="hidden w-1 bg-border hover:bg-primary focus-visible:bg-primary lg:block" aria-label="Resize outline" />
      <SplitterPanel :default-size="54" :min-size="30" :class="['max-lg:!flex-[1_1_0%] overflow-y-auto bg-canvas p-4 md:p-8', mobilePane === 'doc' ? 'block' : 'hidden lg:block']">
        <article class="mx-auto max-w-[720px] origin-top rounded-sm bg-white p-8 text-[#182230] shadow-card md:p-12" :style="{ zoom: zoom / 100 }" aria-label="Document page (prototype rendering)">
          <p class="mb-6 rounded border border-dashed border-[#B54708] bg-[#FFFAEB] p-2 text-xs text-[#7A2E0E]">{{ $t('reader.pdfPlaceholder') }}</p>
          <h2 class="text-center font-serif text-xl font-semibold leading-snug">{{ paper.title }}</h2>
          <p class="mt-3 text-center font-serif text-sm">{{ paper.authors.join(', ') }}</p>
          <h3 class="mt-8 text-center font-serif text-sm font-semibold">Abstract</h3>
          <p class="mt-2 text-justify font-serif text-[14px] leading-relaxed"><mark class="rounded-sm bg-[#FDE68A] px-0.5 text-inherit">{{ firstSentence }}</mark> {{ rest }}</p>
          <p class="mt-6 text-center font-serif text-xs text-[#475467]">— {{ page }} —</p>
        </article>
      </SplitterPanel>
      <SplitterResizeHandle class="hidden w-1 bg-border hover:bg-primary focus-visible:bg-primary lg:block" aria-label="Resize side panel" />
      <SplitterPanel :default-size="28" :min-size="20" :class="['max-lg:!flex-[1_1_0%] flex min-h-0 flex-col border-l border-border bg-surface', mobilePane === 'side' ? 'flex' : 'hidden lg:flex']">
        <TabsRoot default-value="notes" class="flex min-h-0 flex-1 flex-col">
          <TabsList class="flex border-b border-border">
            <TabsTrigger value="notes" :class="tabCls"><span class="inline-flex items-center gap-1.5"><NotebookPen class="size-4" />{{ $t('reader.notes') }}</span></TabsTrigger>
            <TabsTrigger value="chat" :class="tabCls"><span class="inline-flex items-center gap-1.5"><MessageSquare class="size-4" />{{ $t('reader.chat') }}</span></TabsTrigger>
          </TabsList>
          <TabsContent value="notes" class="flex-1 overflow-y-auto p-3">
            <div class="rounded-md border border-border p-3">
              <p class="flex items-center gap-1.5 text-xs font-medium text-muted"><Highlighter class="size-3.5 text-warning" />{{ $t('reader.highlights') }} · p. 1</p>
              <blockquote class="mt-2 border-l-2 border-[#FDB022] pl-2 font-serif text-sm">{{ firstSentence }}</blockquote>
            </div>
            <div v-for="n in paperNotes" :key="n.id" class="mt-3 rounded-md border border-border p-3 text-sm">{{ n.body }}<p class="mt-2 text-xs text-muted">{{ n.updatedAt }}</p></div>
            <label for="new-note" class="sr-only">{{ $t('reader.addNote') }}</label>
            <textarea id="new-note" rows="3" class="mt-3 w-full rounded-md border border-border-strong bg-surface p-2 text-sm placeholder:text-muted" :placeholder="$t('reader.addNote') + '…'" />
          </TabsContent>
          <TabsContent value="chat" class="flex-1 overflow-y-auto p-3">
            <Badge class="mb-3">{{ $t('reader.scope') }}</Badge>
            <EmptyState :icon="Bot" :title="$t('settings.notConfigured')" :body="$t('reader.chatDisabled')" />
          </TabsContent>
        </TabsRoot>
      </SplitterPanel>
    </SplitterGroup>
  </div>
</template>
