import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, ensureCsrf, unwrap, type User } from '@/lib/api/client'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const loaded = ref(false)

  async function load(): Promise<User | null> {
    if (loaded.value) return user.value
    const r = await api.GET('/api/v1/auth/me')
    user.value = r.response.ok ? (r.data ?? null) : null
    loaded.value = true
    return user.value
  }
  async function login(email: string, password: string) {
    await ensureCsrf()
    user.value = unwrap(await api.POST('/api/v1/auth/login', { body: { email, password } }))
    loaded.value = true
  }
  async function register(email: string, password: string, display_name: string) {
    await ensureCsrf()
    user.value = unwrap(await api.POST('/api/v1/auth/register', { body: { email, password, display_name } }))
    loaded.value = true
  }
  async function logout() {
    await api.POST('/api/v1/auth/logout')
    user.value = null
  }
  return { user, loaded, load, login, register, logout }
})
