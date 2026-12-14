<script setup lang="ts">
import PageHeader from '@/components/ui/PageHeader.vue'
import ReviewList from './ReviewList.vue'
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <PageHeader :title="$t('reviews.title')" :subtitle="$t('reviews.subtitle')" :prototype="false" />
    <ReviewList />
  </div>
</template>
