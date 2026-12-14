<script setup lang="ts">
import { ref, watch } from 'vue'
import Drawer from '@/components/ui/Drawer.vue'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import { ApiError } from '@/lib/api/client'
import { getCitationMetadata, putCitationMetadata, type CslFields } from '@/lib/documents'
import { toast } from '@/lib/toast'
import { useI18n } from 'vue-i18n'

const open = defineModel<boolean>('open', { default: false })
const props = defineProps<{ itemId: string | null }>()
const emit = defineEmits<{ saved: [] }>()
const { t } = useI18n()

type Form = Record<'type' | 'title' | 'authors' | 'year' | 'container_title' | 'volume' | 'issue' | 'page' | 'publisher' | 'doi' | 'url', string>
const TEXT: (keyof Form)[] = ['title', 'container_title', 'volume', 'issue', 'page', 'publisher', 'doi', 'url']
const TYPES = ['article-journal', 'article', 'paper-conference', 'book', 'chapter', 'report', 'thesis', 'webpage']
const form = ref<Form | null>(null)
const initial = ref<Form | null>(null)
const overrides = ref<CslFields>({})
const source = ref<Record<string, string>>({})
const errors = ref<Record<string, string[]>>({})
const busy = ref(false)

type Name = { family?: string; given?: string; literal?: string }
const nameLine = (n: Name) => n.literal ?? [n.family, n.given].filter(Boolean).join(', ')
function parseNames(s: string): Name[] {
  return s.split('\n').map((l) => l.trim()).filter(Boolean).map((l) => {
    if (!l.includes(',')) return { literal: l }
    const [family, ...rest] = l.split(',')
    const given = rest.join(',').trim()
    return given ? { family: family!.trim(), given } : { family: family!.trim() }
  })
}
function toForm(e: Record<string, unknown>): Form {
  const f = Object.fromEntries(TEXT.map((k) => [k, String(e[k] ?? '')])) as Form
  f.type = String(e.type ?? 'article')
  f.year = e.year ? String(e.year) : ''
  f.authors = ((e.authors as Name[] | undefined) ?? []).map(nameLine).join('\n')
  return f
}
watch([open, () => props.itemId], async ([o, id]) => {
  if (!o || !id) return
  form.value = null
  errors.value = {}
  try {
    const m = await getCitationMetadata(id)
    form.value = toForm(m.effective)
    initial.value = { ...form.value }
    overrides.value = m.overrides as CslFields
    source.value = m.source
  } catch (e) { toast(String(e), 'error'); open.value = false }
}, { immediate: true })

async function save() {
  if (!form.value || !initial.value || !props.itemId) return
  const next: Record<string, unknown> = { ...overrides.value }
  for (const k of Object.keys(form.value) as (keyof Form)[]) {
    if (form.value[k] === initial.value[k]) continue
    if (k === 'authors') next.authors = parseNames(form.value.authors)
    else if (k === 'year') next.year = form.value.year ? Number(form.value.year) : null
    else next[k] = form.value[k].trim()
  }
  await put(next as CslFields)
}
async function put(o: CslFields) {
  busy.value = true
  errors.value = {}
  try {
    await putCitationMetadata(props.itemId!, o)
    toast(t('documents.metadataSaved'))
    emit('saved')
    open.value = false
  } catch (e) {
    if (e instanceof ApiError && e.body.fields) errors.value = Object.fromEntries(Object.entries(e.body.fields).map(([k, v]) => [k.replace(/^overrides\.?/, '') || 'form', v]))
    else toast(String(e), 'error')
  } finally { busy.value = false }
}
const fieldErr = (k: string) => Object.entries(errors.value).filter(([f]) => f === k || f.startsWith(`${k}.`) || f === 'overrides').flatMap(([, v]) => v).join(' ')
</script>
<template>
  <Drawer v-model:open="open" :title="$t('documents.fixMetadata')" :description="$t('documents.fixMetadataHint')">
    <form v-if="form" id="csl-form" class="flex flex-col gap-3" @submit.prevent="save">
      <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.type') }}<Select v-model="form.type" :options="TYPES.map((v) => ({ value: v, label: $t(`documents.types.${v}`) }))" /></label>
      <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.title') }}<Input v-model="form.title" required /></label>
      <label class="flex flex-col gap-1 text-sm font-medium">
        <span>{{ $t('documents.fields.authors') }} <span class="font-normal text-muted">{{ $t('documents.authorsHint') }}</span></span>
        <textarea v-model="form.authors" rows="4" class="rounded-md border border-border-strong bg-surface px-3 py-2 text-sm" :aria-invalid="!!fieldErr('authors')" />
        <span v-if="fieldErr('authors')" class="text-xs text-error">{{ fieldErr('authors') }}</span>
      </label>
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.year') }}<Input v-model="form.year" inputmode="numeric" :aria-invalid="!!fieldErr('year')" /><span v-if="fieldErr('year')" class="text-xs text-error">{{ fieldErr('year') }}</span></label>
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.volume') }}<Input v-model="form.volume" /></label>
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.issue') }}<Input v-model="form.issue" /></label>
        <label class="flex flex-col gap-1 text-sm font-medium">{{ $t('documents.fields.page') }}<Input v-model="form.page" /></label>
      </div>
      <label v-for="k in (['container_title', 'publisher', 'doi', 'url'] as const)" :key="k" class="flex flex-col gap-1 text-sm font-medium">
        {{ $t(`documents.fields.${k}`) }}<Input v-model="form[k]" :aria-invalid="!!fieldErr(k)" /><span v-if="fieldErr(k)" class="text-xs text-error">{{ fieldErr(k) }}</span>
      </label>
      <p class="text-xs text-muted">{{ $t('documents.correctedFields', { n: Object.values(source).filter((s) => s === 'override').length }) }}</p>
    </form>
    <p v-else class="text-sm text-muted">{{ $t('common.loading') }}</p>
    <template #footer>
      <Button v-if="Object.keys(overrides).length" variant="ghost" :disabled="busy" @click="put({})">{{ $t('documents.resetMetadata') }}</Button>
      <span class="flex-1" />
      <Button variant="secondary" @click="open = false">{{ $t('common.cancel') }}</Button>
      <Button type="submit" form="csl-form" :disabled="busy || !form">{{ $t('common.save') }}</Button>
    </template>
  </Drawer>
</template>
