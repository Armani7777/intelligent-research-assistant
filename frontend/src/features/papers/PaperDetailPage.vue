<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { BookmarkPlus, BookOpen, ExternalLink, Quote, ArrowLeft } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import Button from '@/components/ui/Button.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PaperMeta from './PaperMeta.vue'
import { paperById } from '@/lib/prototype'
import { toast } from '@/lib/toast'
const route = useRoute()
const paper = computed(() => paperById(String(route.params.id)))
</script>
<template>
  <div class="mx-auto flex max-w-4xl flex-col gap-5 p-4 md:p-6">
    <Button variant="link" class="self-start" @click="$router.back()"><ArrowLeft />Back</Button>
    <EmptyState v-if="!paper" title="Paper not found" body="It may have been removed from your library, or the link is wrong." />
    <template v-else>
      <PageHeader :title="paper.title" :subtitle="paper.authors.join(', ')" />
      <div class="flex flex-wrap gap-2">
        <Button @click="toast($t('common.saved') + ' (prototype)', 'success')"><BookmarkPlus />{{ $t('paper.save') }}</Button>
        <Button variant="secondary" @click="$router.push(`/app/read/${paper.id}`)"><BookOpen />{{ $t('common.read') }}</Button>
        <Button variant="secondary" @click="toast('Citation copied (prototype)')"><Quote />{{ $t('common.cite') }}</Button>
        <Button as="a" variant="secondary" :href="paper.pdfUrl" target="_blank" rel="noopener"><ExternalLink />{{ $t('paper.openPdf') }}</Button>
      </div>
      <section class="rounded-lg border border-border bg-surface p-5"><PaperMeta :paper="paper" full /></section>
      <section class="rounded-lg border border-border bg-surface p-5">
        <h2 class="text-sm font-semibold">{{ $t('paper.references') }}</h2>
        <p class="mt-2 text-sm italic text-muted">{{ $t('paper.referencesUnavailable') }}</p>
      </section>
    </template>
  </div>
</template>
