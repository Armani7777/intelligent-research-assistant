<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { BookOpen, FileUp, Loader2, Trash2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import FileStatus from './FileStatus.vue'
import { deleteFile, listItemFiles, MAX_PDF_BYTES, PENDING, uploadPdf, type PaperFile } from '@/lib/files'
import { useLibraryStore } from '@/lib/library'
import { ApiError } from '@/lib/api/client'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

/** PDFs attached to one library item: upload, parse status (polled while pending), open in reader, delete. */
const props = defineProps<{ itemId: string }>()
const { t } = useI18n()
const lib = useLibraryStore()
const files = ref<PaperFile[] | null>(null)
const busy = ref(false)
const error = ref('')
const input = ref<HTMLInputElement | null>(null)
const toDelete = ref<PaperFile | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

async function load() {
  clearTimeout(timer)
  try { files.value = await listItemFiles(props.itemId) } catch { files.value = [] }
  if (files.value.some((f) => PENDING.includes(f.status))) timer = setTimeout(load, 1500)
}
watch(() => props.itemId, load, { immediate: true })
onBeforeUnmount(() => clearTimeout(timer))

async function pick(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  ;(e.target as HTMLInputElement).value = ''
  if (!f) return
  error.value = ''
  if (f.size > MAX_PDF_BYTES) { error.value = t('reader.tooLarge'); return }
  busy.value = true
  try {
    await uploadPdf(props.itemId, f)
    await load()
    lib.changed()
  } catch (err) {
    error.value = err instanceof ApiError ? (err.body.fields.file?.[0] ?? err.body.message) : String(err)
  } finally { busy.value = false }
}
async function remove() {
  if (!toDelete.value) return
  await deleteFile(toDelete.value.id)
  toast(t('reader.fileDeleted'))
  await load()
  lib.changed()
}
const size = (n: number) => (n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)
</script>
<template>
  <div class="flex flex-col gap-2" data-testid="file-attachments">
    <div class="flex items-center justify-between gap-2">
      <h2 class="text-sm font-semibold">{{ $t('reader.pdf') }}</h2>
      <Button variant="secondary" size="sm" :disabled="busy" data-testid="attach-pdf" @click="input?.click()"><Loader2 v-if="busy" class="animate-spin" /><FileUp v-else />{{ $t('reader.attach') }}</Button>
      <input ref="input" type="file" accept="application/pdf,.pdf" class="sr-only" tabindex="-1" :aria-label="$t('reader.attach')" data-testid="pdf-input" @change="pick" />
    </div>
    <p v-if="error" class="rounded-md border border-error/40 bg-error-soft p-2 text-sm text-error" role="alert" data-testid="upload-error">{{ error }}</p>
    <p v-if="files && !files.length && !error" class="text-sm text-muted">{{ $t('reader.noFiles') }}</p>
    <ul v-if="files?.length" class="flex flex-col gap-2">
      <li v-for="f in files" :key="f.id" class="flex flex-col gap-2 rounded-md border border-border p-2">
        <div class="min-w-0">
          <p class="truncate text-sm font-medium" :title="f.filename">{{ f.filename }}</p>
          <p class="text-xs text-muted">{{ size(f.size_bytes) }}<template v-if="f.page_count"> · {{ $t('reader.pages', { n: f.page_count }) }}</template></p>
          <p v-if="f.status_detail" class="mt-1 text-xs" :class="f.status === 'ready' ? 'text-muted' : 'text-warning'">{{ f.status_detail }}</p>
        </div>
        <div class="flex items-center gap-2">
          <FileStatus :status="f.status" />
          <Button as="RouterLink" :to="`/app/read/${f.id}`" size="sm" class="ml-auto" data-testid="open-reader"><BookOpen />{{ $t('common.read') }}</Button>
          <Button variant="ghost" size="icon-sm" class="text-error" :aria-label="`${$t('reader.deleteFile')}: ${f.filename}`" @click="toDelete = f"><Trash2 /></Button>
        </div>
      </li>
    </ul>
    <ConfirmDialog :open="!!toDelete" :title="$t('reader.deleteFileTitle')" :body="$t('reader.deleteFileBody')" :confirm-label="$t('reader.deleteFile')" @update:open="(v) => { if (!v) toDelete = null }" @confirm="remove" />
  </div>
</template>
