<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from './AuthLayout.vue'
import FormField from './FormField.vue'
import Button from '@/components/ui/Button.vue'
import { useAuthStore } from '@/lib/auth'
import { ApiError } from '@/lib/api/client'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

function safeNext(): string {
  const n = String(route.query.next ?? '')
  return n.startsWith('/app/') ? n : '/app/overview' // only internal paths: no open redirect
}
async function submit() {
  busy.value = true
  error.value = ''
  try {
    await auth.login(email.value, password.value)
    router.replace(safeNext())
  } catch (e) {
    error.value = e instanceof ApiError ? e.body.message : 'Could not reach the server.'
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <AuthLayout :title="$t('auth.login')">
    <form novalidate @submit.prevent="submit">
      <p v-if="error" role="alert" class="mt-4 rounded-md border border-error/30 bg-error-soft p-2 text-sm text-error">{{ error }}</p>
      <FormField id="email" v-model="email" :label="$t('auth.email')" type="email" autocomplete="email" />
      <FormField id="password" v-model="password" :label="$t('auth.password')" type="password" autocomplete="current-password" />
      <Button type="submit" class="mt-6 w-full" :disabled="busy">{{ $t('auth.login') }}</Button>
    </form>
    <p class="mt-4 text-sm text-muted">{{ $t('auth.noAccount') }} <RouterLink :to="{ path: '/register', query: route.query }" class="text-primary hover:underline">{{ $t('auth.register') }}</RouterLink></p>
  </AuthLayout>
</template>
