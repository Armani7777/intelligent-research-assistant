<script setup lang="ts">
import { ref, watch } from 'vue'
import { BookmarkCheck, BookmarkPlus, Loader2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import { savePaper, useLibraryStore } from '@/lib/library'
import { useWorkspaceStore } from '@/lib/workspace'
import { useProjectsStore } from '@/lib/projects'
import { toast } from '@/lib/toast'
import { ApiError } from '@/lib/api/client'
import { useI18n } from 'vue-i18n'

const props = withDefaults(defineProps<{ paperId: string; libraryItemId?: string | null; size?: 'sm' | 'md' }>(), { libraryItemId: null, size: 'sm' })
const emit = defineEmits<{ saved: [itemId: string] }>()
const { t } = useI18n()
const ws = useWorkspaceStore()
const projects = useProjectsStore()
const lib = useLibraryStore()
const itemId = ref(props.libraryItemId)
watch(() => props.libraryItemId, (v) => (itemId.value = v))
const busy = ref(false)

async function save() {
  busy.value = true
  try {
    // Saving while a project is selected also links the paper to that project (the visible project context).
    const project = await projects.contextProject(ws.projectId)
    const item = await savePaper({ paper_id: props.paperId, project_id: project?.id ?? null })
    itemId.value = item.id
    emit('saved', item.id)
    lib.changed()
    toast(project ? t('library.savedTo', { project: project.title }) : t('library.saved'), 'success')
  } catch (e) {
    toast(e instanceof ApiError ? e.body.message : String(e), 'error')
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <Button v-if="itemId" as="RouterLink" variant="ghost" :size="size" :to="`/app/library?item=${itemId}`" data-testid="in-library">
    <BookmarkCheck class="text-success" />{{ $t('library.inLibrary') }}
  </Button>
  <Button v-else variant="secondary" :size="size" :disabled="busy" data-testid="save-to-library" @click.stop="save">
    <Loader2 v-if="busy" class="animate-spin" /><BookmarkPlus v-else />{{ $t('library.save') }}
  </Button>
</template>
