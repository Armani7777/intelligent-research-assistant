<script setup lang="ts">
import { ref, watch } from 'vue'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle, DialogDescription } from 'reka-ui'
import Button from '@/components/ui/Button.vue'
import { ApiError, type Project } from '@/lib/api/client'
import { createProject, updateProject } from '@/lib/projects'

const open = defineModel<boolean>('open', { default: false })
const props = defineProps<{ project?: Project | null }>()
const emit = defineEmits<{ saved: [Project] }>()
const title = ref('')
const question = ref('')
const description = ref('')
const fields = ref<Record<string, string[]>>({})
const error = ref('')
const busy = ref(false)
watch(open, (o) => {
  if (!o) return
  title.value = props.project?.title ?? ''
  question.value = props.project?.question ?? ''
  description.value = props.project?.description ?? ''
  fields.value = {}
  error.value = ''
})
async function submit() {
  busy.value = true
  try {
    const body = { title: title.value, question: question.value, description: description.value }
    const p = props.project ? await updateProject(props.project.id, body) : await createProject(body)
    emit('saved', p)
    open.value = false
  } catch (e) {
    if (e instanceof ApiError) { fields.value = e.body.fields; error.value = e.body.message } else error.value = 'Could not reach the server.'
  } finally {
    busy.value = false
  }
}
const input = 'w-full rounded-md border border-border-strong bg-surface px-3 text-sm aria-[invalid=true]:border-error'
</script>
<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-[var(--overlay)]" />
      <DialogContent class="fixed left-1/2 top-1/2 z-50 w-[min(94vw,34rem)] -translate-x-1/2 -translate-y-1/2 rounded-lg border border-border bg-surface p-5 shadow-card">
        <DialogTitle class="text-base font-semibold">{{ project ? $t('projects.edit') : $t('projects.new') }}</DialogTitle>
        <DialogDescription class="mt-1 text-sm text-muted">{{ $t('projects.formHint') }}</DialogDescription>
        <form class="mt-4 space-y-4" novalidate @submit.prevent="submit">
          <p v-if="error && !Object.keys(fields).length" role="alert" class="text-sm text-error">{{ error }}</p>
          <div>
            <label for="pf-title" class="mb-1 block text-sm font-medium">{{ $t('common.title') }}</label>
            <input id="pf-title" v-model="title" maxlength="200" required :class="[input, 'h-10']" :aria-invalid="!!fields.title" />
            <p v-if="fields.title" class="mt-1 text-xs text-error">{{ fields.title.join(' ') }}</p>
          </div>
          <div>
            <label for="pf-question" class="mb-1 block text-sm font-medium">{{ $t('projects.question') }}</label>
            <textarea id="pf-question" v-model="question" rows="3" maxlength="2000" :class="[input, 'py-2']" />
          </div>
          <div>
            <label for="pf-desc" class="mb-1 block text-sm font-medium">{{ $t('projects.description') }}</label>
            <textarea id="pf-desc" v-model="description" rows="3" maxlength="10000" :class="[input, 'py-2']" />
          </div>
          <div class="flex justify-end gap-2">
            <Button variant="secondary" @click="open = false">{{ $t('common.cancel') }}</Button>
            <Button type="submit" :disabled="busy || !title.trim()">{{ $t('common.save') }}</Button>
          </div>
        </form>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
