<script setup lang="ts">
import { computed } from 'vue'
import { NodeViewWrapper, nodeViewProps } from '@tiptap/vue-3'
import { useI18n } from 'vue-i18n'
import type { CitationOptions } from './citation'

const props = defineProps(nodeViewProps)
const { t } = useI18n()
const opts = computed(() => props.extension.options as CitationOptions)
const label = computed(() => opts.value.labels?.value[props.node.attrs.id as string])
const text = computed(() => label.value?.text || '…')
const missing = computed(() => !!label.value?.missing)
function open() { if (props.editor.isEditable) opts.value.onOpen(props.node.attrs as never, props.getPos() ?? 0) }
</script>
<template>
  <NodeViewWrapper as="span" class="citation-node">
    <button
      type="button"
      contenteditable="false"
      class="mx-0.5 rounded px-1 font-sans text-[0.85em] outline-offset-1"
      :class="[missing ? 'bg-error-soft text-error line-through decoration-1' : 'bg-primary-soft text-primary', selected && 'outline outline-2 outline-primary']"
      :aria-label="missing ? t('documents.citationMissing', { text }) : t('documents.citationLabel', { text })"
      :title="missing ? t('documents.citationMissingHint') : t('documents.citationEdit')"
      @click="open"
    >{{ text }}</button>
  </NodeViewWrapper>
</template>
