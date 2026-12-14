<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import DocumentList from './DocumentList.vue'
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('documents.title')" :subtitle="$t('documents.subtitle')" :prototype="false" />
    <DocumentList />
  </div>
</template>
