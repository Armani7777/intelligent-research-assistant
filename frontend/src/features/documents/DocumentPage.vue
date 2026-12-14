<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, useRoute } from 'vue-router'
import { useEditor, EditorContent, type Editor } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import Placeholder from '@tiptap/extension-placeholder'
import {
  AlertTriangle, Bold, BookMarked, Check, CloudOff, Download, FileSearch, History, Italic, Link2, List, ListOrdered,
  Loader2, Quote, Redo2, Strikethrough, TextQuote, Undo2, Wrench,
} from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Input from '@/components/ui/Input.vue'
import Select from '@/components/ui/Select.vue'
import Drawer from '@/components/ui/Drawer.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { ApiError } from '@/lib/api/client'
import { Autosaver, type SaveState } from '@/lib/autosave'
import {
  exportUrl, getBibliography, getDocument, restoreSnapshot, saveDocument, STYLES,
  type Bibliography, type CitationAttrs, type CitationStyle, type Doc, type OutlineEntry,
} from '@/lib/documents'
import { useWorkspaceStore } from '@/lib/workspace'
import { toast } from '@/lib/toast'
import { Citation, type CiteLabel } from './citation'
import CitationPicker from './CitationPicker.vue'
import CitationMetadataDrawer from './CitationMetadataDrawer.vue'
import VersionsDrawer from './VersionsDrawer.vue'
import './doc.css'

const route = useRoute()
const { t } = useI18n()
const docId = computed(() => String(route.params.id))

const state = ref<'loading' | 'ready' | 'notfound' | 'error'>('loading')
const err = ref({ message: '', rid: '' })
const doc = ref<Doc | null>(null)
const title = ref('')
const style = ref<CitationStyle>('apa')
const saveState = ref<SaveState>('saved')
const saveError = ref('')
const conflictRev = ref(0)
const bib = ref<Bibliography | null>(null)
const bibError = ref(false)
const labels = ref<Record<string, CiteLabel>>({})
const outline = ref<OutlineEntry[]>([])
const counts = ref<Record<string, number>>({})
const picker = ref<{ open: boolean; initial: CitationAttrs['items'] | null; pos: number | null }>({ open: false, initial: null, pos: null })
const metaItem = ref<string | null>(null)
const metaOpen = ref(false)
const versionsOpen = ref(false)
const sourcesOpen = ref(false)
const linkOpen = ref(false)
const linkHref = ref('')
const saver = shallowRef<Autosaver | null>(null)

const editor = useEditor({
  extensions: [
    StarterKit.configure({ heading: { levels: [1, 2, 3] }, underline: false, trailingNode: false, link: { openOnClick: false, autolink: true, defaultProtocol: 'https' } }),
    Placeholder.configure({ placeholder: () => t('documents.placeholder') }),
    Citation.configure({ label: (id) => labels.value[id], onOpen: (attrs, pos) => openPicker(attrs.items, pos) }),
  ],
  editorProps: { attributes: { class: 'doc-prose focus:outline-none min-h-[50vh]', 'aria-label': 'Document body', role: 'textbox', 'aria-multiline': 'true' } },
  onUpdate: ({ editor: e }) => {
    scan(e as Editor)
    saver.value?.change({ content: e.getJSON() })
  },
})

function scan(e: Editor) {
  const o: OutlineEntry[] = []
  const c: Record<string, number> = {}
  e.state.doc.descendants((n, pos) => {
    if (n.type.name === 'heading') o.push({ level: n.attrs.level as number, text: n.textContent, pos })
    if (n.type.name === 'citation') for (const it of n.attrs.items as CitationAttrs['items']) c[it.item_id] = (c[it.item_id] ?? 0) + 1
  })
  outline.value = o
  counts.value = c
}

async function load() {
  state.value = 'loading'
  saver.value?.dispose()
  try {
    const d = await getDocument(docId.value)
    doc.value = d
    title.value = d.title
    style.value = d.citation_style
    useWorkspaceStore().setProject(d.project.id)
    saver.value = new Autosaver(d.revision, async (base, patch, keepMine) => {
      const r = await saveDocument(d.id, base, patch, keepMine)
      if (!r.ok) return r
      if (doc.value) Object.assign(doc.value, r.doc)
      if ('content' in patch || 'citation_style' in patch) scheduleBib()
      return { ok: true, revision: r.doc.revision }
    }, {
      onState: (s, info) => {
        saveState.value = s
        conflictRev.value = info.conflictRevision ?? 0
        saveError.value = s === 'error' ? (info.error instanceof ApiError ? Object.values(info.error.body.fields).flat()[0] ?? info.error.body.message : String(info.error)) : ''
      },
    })
    saveState.value = 'saved'
    editor.value?.commands.setContent(d.content as never, { emitUpdate: false })
    if (editor.value) scan(editor.value)
    state.value = 'ready'
    await refreshBib()
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) state.value = 'notfound'
    else { err.value = e instanceof ApiError ? { message: e.body.message, rid: e.body.request_id } : { message: String(e), rid: '' }; state.value = 'error' }
  }
}
watch([docId, () => !!editor.value], ([, ready]) => { if (ready) void load() }, { immediate: true })

let bibTimer: ReturnType<typeof setTimeout> | undefined
function scheduleBib() { clearTimeout(bibTimer); bibTimer = setTimeout(refreshBib, 250) }
async function refreshBib() {
  if (!doc.value) return
  try {
    const b = await getBibliography(doc.value.id, style.value)
    bib.value = b
    bibError.value = false
    labels.value = Object.fromEntries(b.citations.map((c) => [c.id, { text: c.text, missing: c.missing_item_ids.length > 0 }]))
  } catch { bibError.value = true }
}

watch(title, (v) => {
  if (!doc.value || v === doc.value.title) return
  if (v.trim()) saver.value?.change({ title: v.trim() })
})
watch(style, (v) => { if (doc.value && v !== doc.value.citation_style) saver.value?.change({ citation_style: v }) })

/** Save everything now. Returns false if something could not be saved (offline, conflict or error). */
async function flush(): Promise<boolean> {
  if (!saver.value) return true
  await saver.value.flush()
  return !saver.value.hasPending && saveState.value === 'saved'
}

async function loadTheirs() {
  const d = await getDocument(docId.value)
  doc.value = d
  title.value = d.title
  style.value = d.citation_style
  editor.value?.commands.setContent(d.content as never, { emitUpdate: false })
  if (editor.value) scan(editor.value)
  await saver.value?.resolve(false, d.revision)
  await refreshBib()
  toast(t('documents.loadedTheirs'))
}
async function keepMine() {
  await saver.value?.resolve(true)
  scheduleBib()
}

async function restore(snapshotId: string) {
  if (!(await flush())) { toast(t('documents.saveFirst'), 'error'); return }
  try {
    const d = await restoreSnapshot(snapshotId, saver.value!.revision)
    doc.value = d
    title.value = d.title
    editor.value?.commands.setContent(d.content as never, { emitUpdate: false })
    if (editor.value) scan(editor.value)
    saver.value!.revision = d.revision
    await refreshBib()
    toast(t('documents.restored'))
  } catch (e) { toast(e instanceof ApiError ? e.body.message : String(e), 'error') }
}

function openPicker(initial: CitationAttrs['items'] | null = null, pos: number | null = null) {
  picker.value = { open: true, initial, pos }
}
function onInsert(items: CitationAttrs['items']) {
  const e = editor.value
  if (!e) return
  const pos = picker.value.pos
  if (pos !== null) {
    const node = e.state.doc.nodeAt(pos)
    if (node?.type.name === 'citation') e.chain().focus().command(({ tr }) => { tr.setNodeMarkup(pos, undefined, { ...node.attrs, items }); return true }).run()
  } else e.chain().focus().insertCitation(items).run()
  void saver.value?.flush()
}
function onRemove() {
  const e = editor.value
  const pos = picker.value.pos
  if (!e || pos === null) return
  e.chain().focus().deleteRange({ from: pos, to: pos + 1 }).run()
}

function goTo(pos: number) {
  const e = editor.value
  if (!e) return
  e.chain().focus().setTextSelection(pos + 1).run()
  e.view.domAtPos(pos + 1).node.parentElement?.scrollIntoView({ block: 'start', behavior: 'smooth' })
}
function setBlock(v: string) {
  const c = editor.value?.chain().focus()
  if (!c) return
  if (v === 'p') c.setParagraph().run()
  else c.setHeading({ level: Number(v) as 1 | 2 | 3 }).run()
}
const blockType = computed(() => {
  const e = editor.value
  if (!e) return 'p'
  for (const l of [1, 2, 3] as const) if (e.isActive('heading', { level: l })) return String(l)
  return 'p'
})
function applyLink() {
  const href = linkHref.value.trim()
  const c = editor.value?.chain().focus().extendMarkRange('link')
  if (!c) return
  if (!href) c.unsetLink().run()
  else if (/^(https?:|mailto:)/i.test(href)) c.setLink({ href }).run()
  else c.setLink({ href: `https://${href}` }).run()
  linkOpen.value = false
}
function toggleLink() {
  linkHref.value = (editor.value?.getAttributes('link').href as string | undefined) ?? ''
  linkOpen.value = !linkOpen.value
}
function onKey(ev: KeyboardEvent) {
  const mod = ev.metaKey || ev.ctrlKey
  if (mod && ev.key.toLowerCase() === 's') { ev.preventDefault(); void flush() }
  if (mod && ev.altKey && ev.code === 'KeyC') { ev.preventDefault(); openPicker() }
}

const tools = computed(() => {
  const e = editor.value
  return [
    { key: 'undo', icon: Undo2, run: () => e?.chain().focus().undo().run(), active: false, disabled: !e?.can().undo() },
    { key: 'redo', icon: Redo2, run: () => e?.chain().focus().redo().run(), active: false, disabled: !e?.can().redo() },
    { key: 'bold', icon: Bold, run: () => e?.chain().focus().toggleBold().run(), active: !!e?.isActive('bold') },
    { key: 'italic', icon: Italic, run: () => e?.chain().focus().toggleItalic().run(), active: !!e?.isActive('italic') },
    { key: 'strike', icon: Strikethrough, run: () => e?.chain().focus().toggleStrike().run(), active: !!e?.isActive('strike') },
    { key: 'bulletList', icon: List, run: () => e?.chain().focus().toggleBulletList().run(), active: !!e?.isActive('bulletList') },
    { key: 'orderedList', icon: ListOrdered, run: () => e?.chain().focus().toggleOrderedList().run(), active: !!e?.isActive('orderedList') },
    { key: 'blockquote', icon: TextQuote, run: () => e?.chain().focus().toggleBlockquote().run(), active: !!e?.isActive('blockquote') },
    { key: 'link', icon: Link2, run: toggleLink, active: !!e?.isActive('link') },
  ]
})

const cited = computed(() => {
  const byId = new Map((bib.value?.entries ?? []).map((e) => [e.item_id, e]))
  const missing = new Set(bib.value?.missing_item_ids ?? [])
  return Object.entries(counts.value).map(([id, n]) => ({ id, n, entry: byId.get(id), missing: missing.has(id) }))
})
const hasMissing = computed(() => (bib.value?.missing_item_ids.length ?? 0) > 0)

function beforeUnload(ev: BeforeUnloadEvent) { if (saver.value?.hasPending) { ev.preventDefault(); ev.returnValue = '' } }
window.addEventListener('beforeunload', beforeUnload)
onBeforeRouteLeave(async () => {
  if (await flush()) return true
  return window.confirm(t('documents.leaveUnsaved'))
})
onBeforeUnmount(() => { window.removeEventListener('beforeunload', beforeUnload); saver.value?.dispose(); clearTimeout(bibTimer) })
</script>

<template>
  <div class="flex h-full min-h-0 flex-col" @keydown="onKey">
    <div v-if="state === 'loading'" class="p-6" aria-busy="true"><Skeleton class="h-6 w-1/3" /><Skeleton class="mt-6 h-64 w-full" /></div>
    <EmptyState v-else-if="state === 'notfound'" :icon="FileSearch" :title="$t('documents.notFound')" :body="$t('documents.notFoundBody')" class="m-6">
      <Button as="RouterLink" to="/app/documents" variant="secondary">{{ $t('documents.title') }}</Button>
    </EmptyState>
    <ErrorState v-else-if="state === 'error'" class="m-6" :title="$t('states.errorTitle')" :body="err.message" :request-id="err.rid" @retry="load" />

    <template v-if="doc">
      <div v-show="state === 'ready'" class="flex flex-wrap items-center gap-2 border-b border-border bg-surface px-3 py-2">
        <RouterLink :to="`/app/projects/${doc.project.id}?tab=documents`" class="hidden max-w-40 truncate text-sm text-muted hover:text-fg sm:block">{{ doc.project.title }}</RouterLink>
        <span class="hidden text-muted sm:block" aria-hidden="true">/</span>
        <label class="min-w-40 flex-1 basis-48"><span class="sr-only">{{ $t('documents.docTitle') }}</span>
          <input v-model="title" maxlength="300" class="w-full truncate rounded bg-transparent px-1 py-0.5 text-sm font-semibold hover:bg-surface-muted focus:bg-surface-muted" />
        </label>
        <span class="flex items-center gap-1 text-xs" role="status" aria-live="polite" :class="{ 'text-success': saveState === 'saved', 'text-muted': saveState === 'dirty' || saveState === 'saving', 'text-warning': saveState === 'offline' || saveState === 'conflict', 'text-error': saveState === 'error' }">
          <Check v-if="saveState === 'saved'" class="size-3.5" /><Loader2 v-else-if="saveState === 'saving'" class="size-3.5 animate-spin" /><CloudOff v-else-if="saveState === 'offline'" class="size-3.5" /><AlertTriangle v-else-if="saveState === 'conflict' || saveState === 'error'" class="size-3.5" />
          {{ $t(`documents.state.${saveState}`) }}
        </span>
        <label class="flex items-center gap-1.5 text-xs text-muted">{{ $t('documents.style') }}<Select v-model="style" :options="STYLES" class="h-8" :aria-label="$t('documents.citationStyle')" /></label>
        <Button variant="ghost" size="sm" @click="versionsOpen = true"><History />{{ $t('documents.versions') }}</Button>
        <details class="relative">
          <summary class="inline-flex h-8 cursor-pointer list-none items-center gap-2 rounded-md px-3 text-sm font-medium hover:bg-surface-muted [&::-webkit-details-marker]:hidden"><Download class="size-4" />{{ $t('common.export') }}</summary>
          <div class="absolute right-0 z-20 mt-1 flex w-44 flex-col rounded-md border border-border bg-surface p-1 shadow-card">
            <a v-for="f in (['markdown', 'html'] as const)" :key="f" :href="exportUrl(doc.id, f, style)" download class="rounded px-2 py-1.5 text-sm hover:bg-surface-muted" @click="flush">{{ $t(`documents.export_${f}`) }}</a>
          </div>
        </details>
        <Button variant="ghost" size="sm" class="xl:hidden" @click="sourcesOpen = true"><BookMarked />{{ $t('documents.sources') }}</Button>
      </div>

      <div v-if="saveState === 'conflict'" class="flex flex-wrap items-center gap-3 border-b border-warning/50 bg-warning-soft px-4 py-2.5 text-sm" role="alert">
        <AlertTriangle class="size-4 shrink-0 text-warning" />
        <p class="min-w-0 flex-1">{{ $t('documents.conflict', { n: conflictRev }) }}</p>
        <Button size="sm" variant="secondary" @click="loadTheirs">{{ $t('documents.loadTheirs') }}</Button>
        <Button size="sm" @click="keepMine">{{ $t('documents.keepMine') }}</Button>
      </div>
      <div v-else-if="saveState === 'error'" class="flex flex-wrap items-center gap-3 border-b border-error/40 bg-error-soft px-4 py-2.5 text-sm" role="alert">
        <AlertTriangle class="size-4 shrink-0 text-error" /><p class="min-w-0 flex-1">{{ $t('documents.saveFailed', { reason: saveError }) }}</p>
        <Button size="sm" variant="secondary" @click="saver?.retry()">{{ $t('common.retry') }}</Button>
      </div>
      <div v-else-if="saveState === 'offline'" class="border-b border-warning/50 bg-warning-soft px-4 py-2 text-sm" role="status">{{ $t('documents.offline') }}</div>

      <div v-show="state === 'ready'" class="flex items-center gap-0.5 overflow-x-auto border-b border-border bg-surface px-2 py-1" role="toolbar" :aria-label="$t('documents.formatting')">
        <Select :model-value="blockType" :options="[{ value: 'p', label: $t('documents.paragraph') }, { value: '1', label: $t('documents.heading', { n: 1 }) }, { value: '2', label: $t('documents.heading', { n: 2 }) }, { value: '3', label: $t('documents.heading', { n: 3 }) }]" class="mr-1 h-8" :aria-label="$t('documents.blockType')" @update:model-value="(v) => setBlock(String(v))" />
        <Button v-for="tl in tools" :key="tl.key" variant="ghost" size="icon-sm" class="shrink-0" :aria-label="$t(`documents.tools.${tl.key}`)" :title="$t(`documents.tools.${tl.key}`)" :aria-pressed="tl.active" :disabled="tl.disabled" :class="tl.active ? 'bg-primary-soft text-primary' : undefined" @click="tl.run"><component :is="tl.icon" /></Button>
        <span class="mx-1 h-5 w-px bg-border" aria-hidden="true" />
        <Button variant="ghost" size="sm" :title="$t('documents.insertCitationShortcut')" @click="openPicker()"><Quote />{{ $t('documents.insertCitation') }}</Button>
      </div>
      <form v-if="linkOpen" class="flex items-center gap-2 border-b border-border bg-surface px-3 py-2" @submit.prevent="applyLink">
        <Input v-model="linkHref" class="h-8 max-w-md" placeholder="https://…" :aria-label="$t('documents.linkUrl')" />
        <Button size="sm" type="submit">{{ $t('documents.applyLink') }}</Button>
        <Button size="sm" variant="ghost" @click="linkOpen = false">{{ $t('common.cancel') }}</Button>
      </form>

      <div v-show="state === 'ready'" class="flex min-h-0 flex-1">
        <nav class="hidden w-56 shrink-0 overflow-y-auto border-r border-border bg-surface p-3 lg:block" :aria-label="$t('documents.outline')">
          <p class="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('documents.outline') }}</p>
          <p v-if="!outline.length" class="px-1 text-xs text-muted">{{ $t('documents.outlineEmpty') }}</p>
          <button v-for="o in outline" :key="o.pos" type="button" class="block w-full truncate rounded px-2 py-1 text-left text-sm hover:bg-surface-muted" :class="{ 'pl-5': o.level === 2, 'pl-8 text-muted': o.level === 3 }" @click="goTo(o.pos)">{{ o.text || $t('documents.untitledHeading') }}</button>
        </nav>

        <div class="min-w-0 flex-1 overflow-y-auto bg-canvas p-3 md:p-8">
          <article class="mx-auto max-w-[760px] rounded-md border border-border bg-surface px-5 py-8 md:px-14 md:py-12">
            <EditorContent :editor="editor" />
            <section class="mt-10 border-t border-border pt-6" :aria-label="$t('documents.bibliography')">
              <h2 class="font-serif text-xl font-semibold">{{ $t('documents.bibliography') }}</h2>
              <p v-if="bibError" class="mt-2 text-sm text-error">{{ $t('documents.bibError') }} <Button variant="link" @click="refreshBib">{{ $t('common.retry') }}</Button></p>
              <p v-else-if="bib && !bib.entries.length" class="mt-2 text-sm text-muted">{{ $t('documents.bibEmpty') }}</p>
              <ol v-else-if="bib" class="mt-3 flex list-none flex-col gap-2 font-serif text-[14px] leading-relaxed">
                <!-- eslint-disable-next-line vue/no-v-html -- server output, nh3 allow-list i/b/span/sup/sub, no attributes -->
                <li v-for="e in bib.entries" :key="e.item_id" class="csl-entry" v-html="e.html || e.text" />
              </ol>
              <p v-if="hasMissing" class="mt-3 text-sm text-error">{{ $t('documents.missingSources', { n: bib!.missing_item_ids.length }) }}</p>
              <p v-if="bib" class="mt-4 text-xs text-muted">{{ $t('documents.engine', { style: bib.style_title, engine: bib.engine }) }}</p>
            </section>
          </article>
        </div>

        <aside class="hidden w-80 shrink-0 flex-col overflow-y-auto border-l border-border bg-surface p-3 xl:flex" :aria-label="$t('documents.sources')">
          <p class="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ $t('documents.sourcesCount', { n: cited.length }) }}</p>
          <template v-if="true">
            <p v-if="!cited.length" class="px-1 text-sm text-muted">{{ $t('documents.noSources') }}</p>
            <ul class="flex flex-col gap-2">
              <li v-for="s in cited" :key="s.id" class="rounded-md border p-3 text-sm" :class="s.missing ? 'border-error/50 bg-error-soft' : 'border-border'">
                <div class="flex items-center gap-2"><Badge :tone="s.missing ? 'error' : 'primary'">{{ s.missing ? $t('documents.missing') : $t('documents.citedN', { n: s.n }) }}</Badge></div>
                <p class="mt-1.5 line-clamp-3">{{ s.missing ? $t('documents.missingHint') : s.entry?.text ?? '…' }}</p>
                <Button v-if="!s.missing" variant="link" class="mt-1 text-xs" @click="metaItem = s.id; metaOpen = true"><Wrench class="!size-3" />{{ $t('documents.fixMetadata') }}</Button>
              </li>
            </ul>
          </template>
        </aside>
      </div>

      <Drawer v-model:open="sourcesOpen" :title="$t('documents.sourcesCount', { n: cited.length })">
        <p v-if="!cited.length" class="text-sm text-muted">{{ $t('documents.noSources') }}</p>
        <ul class="flex flex-col gap-2">
          <li v-for="s in cited" :key="s.id" class="rounded-md border p-3 text-sm" :class="s.missing ? 'border-error/50 bg-error-soft' : 'border-border'">
            <Badge :tone="s.missing ? 'error' : 'primary'">{{ s.missing ? $t('documents.missing') : $t('documents.citedN', { n: s.n }) }}</Badge>
            <p class="mt-1.5">{{ s.missing ? $t('documents.missingHint') : s.entry?.text ?? '…' }}</p>
            <Button v-if="!s.missing" variant="link" class="mt-1 text-xs" @click="sourcesOpen = false; metaItem = s.id; metaOpen = true"><Wrench class="!size-3" />{{ $t('documents.fixMetadata') }}</Button>
          </li>
        </ul>
      </Drawer>
      <CitationPicker v-model:open="picker.open" :project-id="doc.project.id" :initial="picker.initial" :editing="picker.pos !== null" @insert="onInsert" @remove="onRemove" />
      <CitationMetadataDrawer v-model:open="metaOpen" :item-id="metaItem" @saved="refreshBib" />
      <VersionsDrawer v-model:open="versionsOpen" :doc-id="doc.id" :flush="flush" @restore="restore" />
    </template>
  </div>
</template>
