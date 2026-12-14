<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { TextLayer, type PDFDocumentProxy, type RenderTask } from 'pdfjs-dist'
import './pdf.css'
import type { Highlight } from '@/lib/files'

export interface Selection { page: number; rects: number[][]; quote: string; anchor: { x: number; y: number } }

const props = defineProps<{ doc: PDFDocumentProxy; scale: number; highlights: Highlight[]; activeHighlight: string | null; term: string }>()
const emit = defineEmits<{ page: [number]; select: [Selection | null]; highlightClick: [string] }>()

const sizes = ref<{ w: number; h: number }[]>([])
const scroller = ref<HTMLElement | null>(null)
const pageEls = new Map<number, HTMLElement>()
const rendered = new Map<number, number>() // page -> scale it was rendered at
const tasks = new Map<number, RenderTask>()
let io: IntersectionObserver | null = null
let pageIo: IntersectionObserver | null = null
const visible = new Set<number>()

async function loadSizes() {
  const out = []
  for (let i = 1; i <= props.doc.numPages; i++) {
    const vp = (await props.doc.getPage(i)).getViewport({ scale: 1 })
    out.push({ w: vp.width, h: vp.height })
  }
  sizes.value = out
}

async function renderPage(n: number) {
  const el = pageEls.get(n)
  if (!el || rendered.get(n) === props.scale) return
  rendered.set(n, props.scale)
  tasks.get(n)?.cancel()
  const page = await props.doc.getPage(n)
  const vp = page.getViewport({ scale: props.scale })
  const ratio = window.devicePixelRatio || 1
  const canvas = el.querySelector('canvas')!
  canvas.width = Math.floor(vp.width * ratio)
  canvas.height = Math.floor(vp.height * ratio)
  const task = page.render({ canvas, canvasContext: canvas.getContext('2d')!, viewport: vp, transform: ratio !== 1 ? [ratio, 0, 0, ratio, 0, 0] : undefined })
  tasks.set(n, task)
  try { await task.promise } catch { return } // cancelled by a newer render
  const tl = el.querySelector<HTMLElement>('.textLayer')!
  tl.replaceChildren()
  await new TextLayer({ textContentSource: page.streamTextContent(), container: tl, viewport: vp }).render()
  markTerm(n)
}

function markTerm(n: number) {
  const tl = pageEls.get(n)?.querySelector('.textLayer')
  if (!tl) return
  const q = props.term.trim().toLowerCase()
  tl.querySelectorAll('span').forEach((s) => s.classList.toggle('ira-hit', !!q && (s.textContent ?? '').toLowerCase().includes(q)))
}

function observe() {
  io?.disconnect(); pageIo?.disconnect()
  io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const n = Number((e.target as HTMLElement).dataset.page)
      if (e.isIntersecting) { visible.add(n); void renderPage(n) } else visible.delete(n)
    }
  }, { root: scroller.value, rootMargin: '800px 0px' })
  // The current page is the one crossing the upper third of the viewport.
  pageIo = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) emit('page', Number((e.target as HTMLElement).dataset.page))
  }, { root: scroller.value, rootMargin: '-30% 0px -69% 0px' })
  pageEls.forEach((el) => { io!.observe(el); pageIo!.observe(el) })
}

function setRef(n: number, el: unknown) { if (el) pageEls.set(n, el as HTMLElement); else pageEls.delete(n) }

onMounted(async () => { await loadSizes(); await nextTick(); observe() })
onBeforeUnmount(() => { io?.disconnect(); pageIo?.disconnect(); tasks.forEach((t) => t.cancel()) })
watch(() => props.scale, async () => { await nextTick(); visible.forEach((n) => void renderPage(n)) })
watch(() => props.term, () => pageEls.forEach((_, n) => markTerm(n)))

function scrollToPage(n: number, y = 0) {
  const el = pageEls.get(n)
  if (el && scroller.value) scroller.value.scrollTo({ top: el.offsetTop - 16 + y * el.offsetHeight, behavior: 'instant' as ScrollBehavior })
}
defineExpose({ scrollToPage })

/** Turn the current DOM selection into page-relative rectangles (fractions of the page box). */
function onPointerUp() {
  const sel = window.getSelection()
  if (!sel || sel.isCollapsed || !sel.rangeCount) { emit('select', null); return }
  const range = sel.getRangeAt(0)
  const startPage = (range.startContainer.parentElement?.closest('[data-page]') as HTMLElement | null)?.dataset.page
  const endPage = (range.endContainer.parentElement?.closest('[data-page]') as HTMLElement | null)?.dataset.page
  const quote = sel.toString().replace(/\s+/g, ' ').trim()
  if (!startPage || startPage !== endPage || !quote) { emit('select', null); return }
  const pageEl = pageEls.get(Number(startPage))!
  const box = pageEl.getBoundingClientRect()
  const rects = [...range.getClientRects()]
    .filter((r) => r.width > 1 && r.height > 1)
    .map((r) => [(r.left - box.left) / box.width, (r.top - box.top) / box.height, r.width / box.width, r.height / box.height].map((v) => Math.min(1, Math.max(0, Number(v.toFixed(5))))))
    .slice(0, 50)
  if (!rects.length) { emit('select', null); return }
  const last = range.getClientRects()[range.getClientRects().length - 1]!
  emit('select', { page: Number(startPage), rects, quote: quote.slice(0, 5000), anchor: { x: last.right, y: last.bottom } })
}
const colors: Record<string, string> = { yellow: 'rgb(250 204 21 / .38)', green: 'rgb(34 197 94 / .32)', blue: 'rgb(59 130 246 / .3)', pink: 'rgb(236 72 153 / .3)' }
</script>
<template>
  <div ref="scroller" class="h-full overflow-auto bg-surface-muted" data-testid="pdf-scroller" @pointerup="onPointerUp" @keyup.shift="onPointerUp">
    <div class="flex flex-col items-center gap-4 p-4">
      <div v-for="(sz, i) in sizes" :key="i" :ref="(el) => setRef(i + 1, el)" :data-page="i + 1" class="ira-page relative shrink-0 bg-white shadow-card" :style="{ width: `${Math.floor(sz.w * scale)}px`, height: `${Math.floor(sz.h * scale)}px`, '--total-scale-factor': scale }" role="region" :aria-label="$t('reader.pageLabel', { n: i + 1 })" data-testid="pdf-page">
        <canvas class="absolute inset-0 h-full w-full" aria-hidden="true" />
        <div class="pointer-events-none absolute inset-0 z-[1]">
          <template v-for="h in highlights.filter((x) => x.page === i + 1)" :key="h.id">
            <button v-for="(r, j) in h.rects" :key="j" class="pointer-events-auto absolute mix-blend-multiply" :class="activeHighlight === h.id && 'outline outline-2 outline-primary'" :style="{ left: `${r[0]! * 100}%`, top: `${r[1]! * 100}%`, width: `${r[2]! * 100}%`, height: `${r[3]! * 100}%`, background: colors[h.color ?? 'yellow'] }" :aria-label="$t('reader.highlightOn', { quote: h.quote.slice(0, 60) })" :tabindex="j === 0 ? 0 : -1" data-testid="hl-rect" @click="emit('highlightClick', h.id)" />
          </template>
        </div>
        <div class="textLayer" />
      </div>
    </div>
  </div>
</template>
