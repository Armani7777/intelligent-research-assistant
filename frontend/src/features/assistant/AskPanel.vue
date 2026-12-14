<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { AlertTriangle, BookOpen, FileText, MessageSquarePlus, Send, ShieldCheck, Trash2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { ApiError } from '@/lib/api/client'
import { useProjectsStore } from '@/lib/projects'
import { useWorkspaceStore } from '@/lib/workspace'
import { toast } from '@/lib/toast'
import { ask, createConversation, listConversations, listMessages, removeConversation, setConsent, usd, type AssistantMessage, type AssistantStatus, type Conversation } from '@/lib/assistant'

const props = defineProps<{ status: AssistantStatus }>()
const emit = defineEmits<{ status: [AssistantStatus] }>()
const projects = useProjectsStore()
const ws = useWorkspaceStore()
const convs = ref<Conversation[]>([])
const current = ref<Conversation | null>(null)
const messages = ref<AssistantMessage[]>([])
const question = ref('')
const busy = ref(false)
const error = ref('')
const openSource = ref<string | null>(null)
const newScope = ref<string>(ws.projectId ?? '')

const budget = computed(() => props.status.budget)
const left = computed(() => Number(budget.value.cap_usd) - Number(budget.value.spent_usd) - Number(budget.value.reserved_usd))

async function loadConvs() {
  convs.value = await listConversations()
  if (!current.value && convs.value.length) await pick(convs.value[0]!)
}
async function pick(c: Conversation) {
  current.value = c
  messages.value = await listMessages(c.id)
}
async function newConversation() {
  const c = await createConversation({ project_id: newScope.value || null })
  convs.value.unshift(c)
  await pick(c)
}
async function remove(c: Conversation) {
  await removeConversation(c.id)
  convs.value = convs.value.filter((x) => x.id !== c.id)
  if (current.value?.id === c.id) { current.value = null; messages.value = []; if (convs.value.length) await pick(convs.value[0]!) }
}
async function consent(v: boolean) {
  try { emit('status', await setConsent(v)) } catch (e) { toast(String(e), 'error') }
}
async function submit() {
  const q = question.value.trim()
  if (!q || busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (!current.value) await newConversation()
    const m = await ask(current.value!.id, q)
    messages.value.push(m)
    question.value = ''
    await nextTick()
    document.getElementById(`msg-${m.id}`)?.scrollIntoView({ block: 'nearest' })
  } catch (e) {
    error.value = e instanceof ApiError ? e.body.message : String(e)
  } finally {
    busy.value = false
    try { const { getStatus } = await import('@/lib/assistant'); emit('status', await getStatus()) } catch { /* status refresh is best effort */ }
  }
}
function source(m: AssistantMessage, key: string) { return m.sources.find((s) => s.key === key) }
onMounted(async () => { if (!projects.loaded) await projects.refresh().catch(() => {}); if (props.status.configured) await loadConvs() })
watch(() => props.status.configured, (v) => { if (v) void loadConvs() })
</script>

<template>
  <div class="flex flex-col gap-4">
    <!-- Not configured: say so plainly, nothing pretends to answer. -->
    <EmptyState v-if="!status.configured" :icon="ShieldCheck" :title="$t('ask.offTitle')" :body="status.message" data-testid="ask-off">
      <p class="mt-2 max-w-prose text-sm text-muted">{{ $t('ask.offHow') }}</p>
    </EmptyState>

    <!-- Configured but no consent: disclosure first. -->
    <section v-else-if="!status.consent.accepted" class="rounded-lg border border-border bg-surface p-4" aria-labelledby="consent-h" data-testid="consent">
      <h2 id="consent-h" class="text-base font-semibold">{{ $t('ask.consentTitle') }}</h2>
      <p class="mt-2 max-w-prose text-sm">{{ status.disclosure }}</p>
      <p class="mt-2 text-sm text-muted">{{ $t('ask.consentModel', { model: status.model }) }} {{ $t('ask.budgetLine', { spent: usd(budget.spent_usd), cap: usd(budget.cap_usd) }) }}</p>
      <div class="mt-3 flex gap-2"><Button data-testid="consent-accept" @click="consent(true)"><ShieldCheck />{{ $t('ask.consentAccept') }}</Button></div>
    </section>

    <div v-else class="grid gap-4 lg:grid-cols-[16rem_1fr]">
      <aside class="flex flex-col gap-2" :aria-label="$t('ask.conversations')">
        <div class="flex flex-col gap-1">
          <label for="new-scope" class="text-xs text-muted">{{ $t('ask.scope') }}</label>
          <select id="new-scope" v-model="newScope" class="h-9 rounded-md border border-border-strong bg-surface px-2 text-sm">
            <option value="">{{ $t('assistant.wholeLibrary') }}</option>
            <option v-for="p in projects.active" :key="p.id" :value="p.id">{{ p.title }}</option>
          </select>
          <Button variant="secondary" size="sm" data-testid="new-conversation" @click="newConversation"><MessageSquarePlus />{{ $t('ask.new') }}</Button>
        </div>
        <ul class="flex flex-col gap-1" data-testid="conversation-list">
          <li v-for="c in convs" :key="c.id" class="group flex items-center gap-1 rounded-md" :class="current?.id === c.id && 'bg-primary-soft'">
            <button type="button" class="min-w-0 flex-1 truncate px-2 py-1.5 text-left text-sm" :aria-current="current?.id === c.id ? 'true' : undefined" @click="pick(c)">
              {{ c.title }} <span class="text-xs text-muted">· {{ c.project?.title ?? $t('assistant.wholeLibrary') }}</span>
            </button>
            <Button variant="ghost" size="icon" :aria-label="$t('ask.delete', { t: c.title })" @click="remove(c)"><Trash2 /></Button>
          </li>
        </ul>
        <p class="text-xs text-muted" data-testid="budget">{{ $t('ask.budgetLine', { spent: usd(budget.spent_usd), cap: usd(budget.cap_usd) }) }}</p>
        <button type="button" class="self-start text-xs text-muted underline" @click="consent(false)">{{ $t('ask.revoke') }}</button>
      </aside>

      <section class="flex min-w-0 flex-col gap-3" :aria-label="$t('ask.answers')">
        <p v-if="current" class="text-sm text-muted">{{ $t('ask.scopeNow', { s: current.project?.title ?? $t('assistant.wholeLibrary') }) }}</p>
        <ol class="flex flex-col gap-4" data-testid="messages" aria-live="polite">
          <li v-for="m in messages" :id="`msg-${m.id}`" :key="m.id" class="rounded-lg border border-border bg-surface p-4">
            <p class="font-medium">{{ m.question }}</p>
            <div v-if="m.status === 'answered' || m.status === 'insufficient_evidence'" class="mt-2 flex flex-col gap-1.5">
              <p v-if="m.status === 'insufficient_evidence'" class="flex items-center gap-1.5 text-sm text-warning" data-testid="insufficient"><AlertTriangle class="size-4" aria-hidden="true" />{{ $t('ask.insufficient') }}</p>
              <p v-for="(s, i) in m.answer" :key="i" class="font-serif text-[15px] leading-relaxed" :class="!s.supported && 'text-muted'">
                {{ s.text }}
                <template v-for="k in s.sources" :key="k">
                  <button type="button" class="ml-1 rounded bg-primary-soft px-1 align-baseline text-xs font-medium text-primary" :aria-expanded="openSource === m.id + k" :aria-label="$t('ask.sourceLabel', { k, t: source(m, k)?.paper_title ?? '' })" data-testid="source-chip" @click="openSource = openSource === m.id + k ? null : m.id + k">{{ k }}</button>
                </template>
                <Badge v-if="!s.supported && m.status === 'answered'" tone="warning" class="ml-1">{{ $t('ask.unsupported') }}</Badge>
              </p>
              <template v-for="s in m.sources" :key="s.key">
                <div v-if="openSource === m.id + s.key" class="mt-1 rounded-md border border-border bg-surface-muted p-3 text-sm" data-testid="source-detail">
                  <div class="flex flex-wrap items-center gap-2 text-xs text-muted">
                    <span class="font-medium text-fg">{{ s.key }}</span>
                    <Badge v-if="s.kind === 'pdf'" tone="primary"><FileText />{{ $t('assistant.pdfPage', { n: s.page }) }}</Badge>
                    <Badge v-else>{{ $t('assistant.abstract') }}</Badge>
                    <RouterLink :to="`/app/papers/${s.paper_id}`" class="min-w-0 truncate font-medium text-fg hover:text-primary">{{ s.paper_title }}</RouterLink>
                  </div>
                  <p class="mt-2 line-clamp-6 whitespace-pre-line font-serif">{{ s.text }}</p>
                  <Button v-if="s.file_id" as="RouterLink" :to="`/app/read/${s.file_id}?page=${s.page}`" size="sm" variant="secondary" class="mt-2"><BookOpen />{{ $t('assistant.openAtPage', { n: s.page }) }}</Button>
                </div>
              </template>
            </div>
            <p v-else class="mt-2 flex items-center gap-1.5 text-sm text-error" role="alert"><AlertTriangle class="size-4" aria-hidden="true" />{{ m.error }}</p>
            <p class="mt-2 text-xs text-muted" data-testid="message-meta">{{ $t('ask.meta', { model: m.model ?? '—', n: m.sources.length, cost: usd(m.cost_usd) }) }}</p>
          </li>
        </ol>
        <p v-if="!messages.length" class="text-sm text-muted">{{ $t('ask.emptyBody') }}</p>
        <p v-if="error" class="rounded-md border border-error/40 bg-error-soft p-3 text-sm text-error" role="alert" data-testid="ask-error">{{ error }}</p>
        <form class="flex flex-col gap-2" @submit.prevent="submit">
          <label for="question" class="sr-only">{{ $t('ask.placeholder') }}</label>
          <textarea id="question" v-model="question" rows="3" maxlength="2000" class="rounded-md border border-border-strong bg-surface p-3 text-[15px] placeholder:text-muted" :placeholder="$t('ask.placeholder')" data-testid="question" @keydown.ctrl.enter.prevent="submit" @keydown.meta.enter.prevent="submit" />
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p class="text-xs text-muted">{{ $t('ask.hint', { left: usd(Math.max(0, left)) }) }}</p>
            <Button type="submit" :disabled="busy || !question.trim()" data-testid="ask-submit"><Send />{{ busy ? $t('ask.thinking') : $t('ask.send') }}</Button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>
