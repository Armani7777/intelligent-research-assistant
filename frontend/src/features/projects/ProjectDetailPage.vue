<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import PageHeader from '@/components/ui/PageHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PaperRow from '@/features/papers/PaperRow.vue'
import { documents, notes, paperById, projects } from '@/lib/prototype'
const route = useRoute()
const project = computed(() => projects.find((p) => p.id === route.params.id))
const tabCls = '-mb-px border-b-2 border-transparent pb-2 text-sm font-medium text-muted data-[state=active]:border-primary data-[state=active]:text-primary'
</script>
<template>
  <div class="mx-auto flex max-w-5xl flex-col gap-4 p-4 md:p-6">
    <EmptyState v-if="!project" title="Project not found" />
    <template v-else>
      <PageHeader :title="project.title" :subtitle="project.question" />
      <TabsRoot default-value="sources">
        <TabsList class="flex gap-4 border-b border-border">
          <TabsTrigger v-for="t in ['overview', 'sources', 'notes', 'documents']" :key="t" :value="t" :class="tabCls">{{ $t(`projects.tabs.${t}`) }}</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" class="pt-4 text-sm"><p class="text-muted">{{ $t('projects.question') }}</p><p class="mt-1">{{ project.question }}</p></TabsContent>
        <TabsContent value="sources" class="pt-4"><ul class="divide-y divide-border rounded-lg border border-border bg-surface"><li v-for="id in project.paperIds" :key="id" class="p-4"><PaperRow :paper="paperById(id)!" /></li></ul></TabsContent>
        <TabsContent value="notes" class="pt-4"><ul class="space-y-2"><li v-for="n in notes.filter((x) => x.projectId === project!.id)" :key="n.id" class="rounded-md border border-border bg-surface p-3 text-sm">{{ n.body }}</li></ul></TabsContent>
        <TabsContent value="documents" class="pt-4"><ul class="space-y-2"><li v-for="d in documents.filter((x) => x.projectId === project!.id)" :key="d.id"><RouterLink :to="`/app/documents/${d.id}`" class="block rounded-md border border-border bg-surface p-3 text-sm font-medium hover:text-primary">{{ d.title }}</RouterLink></li></ul></TabsContent>
      </TabsRoot>
    </template>
  </div>
</template>
