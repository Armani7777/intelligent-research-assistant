import { defineStore } from 'pinia'
import { ref, watchEffect } from 'vue'

export type ThemeMode = 'light' | 'dark' | 'system'
const KEY = 'ira.theme'

export function resolveTheme(mode: ThemeMode, prefersDark: boolean): 'light' | 'dark' {
  if (mode === 'system') return prefersDark ? 'dark' : 'light'
  return mode
}

export const useThemeStore = defineStore('theme', () => {
  const stored = (typeof localStorage !== 'undefined' && localStorage.getItem(KEY)) as ThemeMode | null
  const mode = ref<ThemeMode>(stored ?? 'system')
  const mq = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null
  const prefersDark = ref(mq?.matches ?? false)
  mq?.addEventListener?.('change', (e) => (prefersDark.value = e.matches))

  watchEffect(() => {
    const resolved = resolveTheme(mode.value, prefersDark.value)
    document.documentElement.classList.toggle('dark', resolved === 'dark')
    localStorage.setItem(KEY, mode.value)
  })

  function setMode(m: ThemeMode) { mode.value = m }
  return { mode, prefersDark, setMode }
})
