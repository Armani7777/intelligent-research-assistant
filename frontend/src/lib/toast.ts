import { reactive } from 'vue'

export interface Toast { id: number; message: string; tone: 'neutral' | 'success' | 'error' }
export const toasts = reactive<Toast[]>([])
let seq = 0
export function toast(message: string, tone: Toast['tone'] = 'neutral', ms = 3500): void {
  const id = ++seq
  toasts.push({ id, message, tone })
  setTimeout(() => {
    const i = toasts.findIndex((t) => t.id === id)
    if (i >= 0) toasts.splice(i, 1)
  }, ms)
}
