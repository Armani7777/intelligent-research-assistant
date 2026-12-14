<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ExternalLink, FileSearch } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import PaperMeta from './PaperMeta.vue'
import SaveToLibrary from '@/features/library/SaveToLibrary.vue'
import ItemNotes from '@/features/notes/ItemNotes.vue'
import FileAttachments from '@/features/reader/FileAttachments.vue'
import { ApiError } from '@/lib/api/client'
import { getPaper, UUID_RX, type PaperDetail } from '@/lib/papers'
import { paperById } from '@/lib/prototype'
import { useI18n } from 'vue-i18n'

const { d } = useI18n()
const route = useRoute()
const id = computed(() => String(route.params.id))
const paper = ref<PaperDetail | null>(null)
const state = ref<'loading' | 'ok' | 'notfound' | 'error' | 'fixture'>('loading')
const err = ref({ message: '', rid: '' })
// Non-UUID ids are prototype fixtures still used by the Reader/Documents mockups (until Phases 5 and 7).
const fixture = computed(() => (UUID_RX.test(id.value) ? undefined : paperById(id.value)))
async function load() {
  if (!UUID_RX.test(id.value)) { state.value = fixture.value ? 'fixture' : 'notfound'; return }
  state.value = 'loading'
  try {
    paper.value = await getPaper(id.value)
    state.value = 'ok'
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) state.value = 'notfound'
    else { err.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }; state.value = 'error' }
  }
}
watch(id, load, { immediate: true })
const dash = (v: unknown) => (v === null || v === undefined || v === '' ? null : v)
</script>
<template>
  <div class="mx-auto flex max-w-4xl flex-col gap-5 p-4 md:p-6">
    <Button variant="link" class="self-start" @click="$router.back()"><ArrowLeft />{{ $t('common.back') }}</Button>
    <div v-if="state === 'loading'" aria-busy="true"><Skeleton class="h-7 w-3/4" /><Skeleton class="mt-3 h-4 w-1/2" /><Skeleton class="mt-6 h-40 w-full" /></div>
    <EmptyState v-else-if="state === 'notfound'" :icon="FileSearch" :title="$t('paper.notFound')" :body="$t('paper.notFoundBody')" />
    <ErrorState v-else-if="state === 'error'" :title="$t('states.errorTitle')" :body="err.message" :request-id="err.rid" @retry="load" />
    <template v-else-if="state === 'fixture' && fixture">
      <PageHeader :title="fixture.title" :subtitle="fixture.authors.join(', ')" />
      <section class="rounded-lg border border-border bg-surface p-5"><PaperMeta :paper="fixture" full /></section>
    </template>
    <template v-else-if="paper">
      <PageHeader :title="paper.title" :subtitle="paper.authors.map((a) => a.name).join(', ') || $t('common.unknown')" :prototype="false" />
      <div class="flex flex-wrap gap-2">
        <SaveToLibrary :paper-id="paper.id" :library-item-id="paper.library_item_id" size="md" @saved="(id) => paper && (paper = { ...paper, library_item_id: id })" />
        <Button v-if="paper.oa_url" as="a" variant="secondary" :href="paper.oa_url" target="_blank" rel="noopener noreferrer"><ExternalLink />{{ $t('paper.openAccessLink') }}</Button>
        <Button v-for="i in paper.identifiers.filter((x) => x.scheme !== 'openalex')" :key="i.scheme" as="a" variant="ghost" :href="i.url" target="_blank" rel="noopener noreferrer"><ExternalLink />{{ i.scheme.toUpperCase() }}</Button>
      </div>
      <section class="rounded-lg border border-border bg-surface p-5" aria-labelledby="h-meta">
        <h2 id="h-meta" class="sr-only">{{ $t('paper.details') }}</h2>
        <dl class="grid grid-cols-1 gap-x-4 gap-y-2 text-sm sm:grid-cols-[9rem_1fr]">
          <dt class="text-muted">{{ $t('paper.published') }}</dt><dd :class="!dash(paper.publication_date ?? paper.year) && 'italic text-muted'">{{ paper.publication_date ?? paper.year ?? $t('common.unknown') }}</dd>
          <dt class="text-muted">{{ $t('paper.venue') }}</dt><dd :class="!paper.venue && 'italic text-muted'">{{ paper.venue ?? $t('common.unknown') }}</dd>
          <dt class="text-muted">{{ $t('paper.type') }}</dt><dd :class="!paper.type && 'italic text-muted'">{{ paper.type ?? $t('common.unknown') }}</dd>
          <dt class="text-muted">{{ $t('paper.citedBy') }}</dt><dd :class="paper.cited_by_count === null && 'italic text-muted'">{{ paper.cited_by_count?.toLocaleString('en') ?? $t('common.unknown') }}</dd>
          <dt class="text-muted">{{ $t('paper.openAccess') }}</dt><dd :class="paper.is_oa === null && 'italic text-muted'">{{ paper.is_oa === null ? $t('common.unknown') : paper.is_oa ? $t('common.yes') : $t('common.no') }}</dd>
          <dt class="text-muted">{{ $t('paper.identifiers') }}</dt>
          <dd class="flex flex-col gap-0.5"><a v-for="i in paper.identifiers" :key="i.scheme" :href="i.url" target="_blank" rel="noopener noreferrer" class="text-primary hover:underline"><span class="text-muted">{{ i.scheme }}:</span> {{ i.value }}</a></dd>
          <dt class="text-muted">{{ $t('paper.provenance') }}</dt>
          <dd class="flex flex-col gap-1"><span v-for="s in paper.provenance" :key="s.provider + s.external_id"><Badge>{{ s.provider }}</Badge> <span class="text-xs text-muted">{{ s.licence }} · {{ $t('paper.retrieved') }} {{ d(new Date(s.retrieved_at), 'short') }}</span></span></dd>
        </dl>
        <h3 class="mt-5 text-sm font-semibold">{{ $t('discover.abstract') }}</h3>
        <p class="mt-2 font-serif text-[15px] leading-relaxed" :class="!paper.abstract && 'italic text-muted'">{{ paper.abstract ?? $t('discover.noAbstract') }}</p>
      </section>
      <section v-if="paper.library_item_id" class="rounded-lg border border-border bg-surface p-5">
        <FileAttachments :item-id="paper.library_item_id" />
      </section>
      <section v-if="paper.library_item_id" class="rounded-lg border border-border bg-surface p-5">
        <ItemNotes :item-id="paper.library_item_id" />
      </section>
      <section class="rounded-lg border border-border bg-surface p-5">
        <h2 class="text-sm font-semibold">{{ $t('paper.references') }}</h2>
        <p class="mt-2 text-sm italic text-muted">{{ $t('paper.referencesUnavailable') }}</p>
      </section>
    </template>
  </div>
</template>
