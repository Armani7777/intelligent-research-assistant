import { Node, mergeAttributes } from '@tiptap/core'
import { VueNodeViewRenderer } from '@tiptap/vue-3'
import { Plugin, PluginKey, type Transaction } from '@tiptap/pm/state'
import type { CitationAttrs } from '@/lib/documents'
import CitationView from './CitationView.vue'

export interface CiteLabel { text: string; missing: boolean }
export interface CitationOptions {
  /** A function, not a ref: TipTap deep-merges options, which would copy a ref and lose reactivity. */
  label: (id: string) => CiteLabel | undefined
  onOpen: (attrs: CitationAttrs, pos: number) => void
}

declare module '@tiptap/core' {
  interface Commands<ReturnType> {
    citation: { insertCitation: (items: CitationAttrs['items']) => ReturnType }
  }
}

const uuid = () => crypto.randomUUID()

/**
 * Inline, atomic citation node. It stores only library item ids (plus a page locator); the visible label is
 * rendered by the server's CSL engine and looked up by the node's stable id.
 */
export const Citation = Node.create<CitationOptions>({
  name: 'citation',
  group: 'inline',
  inline: true,
  atom: true,
  selectable: true,
  draggable: false,

  addOptions() {
    return { label: () => undefined, onOpen: () => {} }
  },

  addAttributes() {
    return {
      id: { default: null, parseHTML: (el) => el.getAttribute('data-id'), renderHTML: (a) => ({ 'data-id': a.id }) },
      items: {
        default: [],
        parseHTML: (el) => { try { return JSON.parse(el.getAttribute('data-items') ?? '[]') } catch { return [] } },
        renderHTML: (a) => ({ 'data-items': JSON.stringify(a.items) }),
      },
    }
  },

  parseHTML() { return [{ tag: 'span[data-citation]' }] },
  renderHTML({ HTMLAttributes }) { return ['span', mergeAttributes(HTMLAttributes, { 'data-citation': '' }), '[citation]'] },
  renderText({ node }) { return this.options.label(node.attrs.id)?.text ?? '[citation]' },

  addNodeView() { return VueNodeViewRenderer(CitationView) },

  addCommands() {
    return {
      insertCitation: (items) => ({ commands }) => commands.insertContent({ type: this.name, attrs: { id: uuid(), items } }),
    }
  },

  addProseMirrorPlugins() {
    // Copy-paste or undo can duplicate a citation; ids must stay unique, so duplicates get a fresh id.
    return [
      new Plugin({
        key: new PluginKey('citation-unique-ids'),
        appendTransaction: (trs, _old, state) => {
          if (!trs.some((t) => t.docChanged)) return null
          const seen = new Set<string>()
          let tr: Transaction | null = null
          state.doc.descendants((node, pos) => {
            if (node.type.name !== 'citation') return
            const id = node.attrs.id as string | null
            if (!id || seen.has(id)) {
              tr = (tr ?? state.tr).setNodeMarkup(pos, undefined, { ...node.attrs, id: uuid() })
            } else seen.add(id)
          })
          return tr
        },
      }),
    ]
  },
})
