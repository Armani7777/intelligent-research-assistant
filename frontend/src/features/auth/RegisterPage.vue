<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import AuthLayout from './AuthLayout.vue'
import FormField from './FormField.vue'
import Button from '@/components/ui/Button.vue'
import { useAuthStore } from '@/lib/auth'
import { ApiError } from '@/lib/api/client'

const auth = useAuthStore()
const router = useRouter()
const name = ref('')
const email = ref('')
const password = ref('')
const fields = ref<Record<string, string[]>>({})
const error = ref('')
const busy = ref(false)
async function submit() {
  busy.value = true
  error.value = ''
  fields.value = {}
  try {
    await auth.register(email.value, password.value, name.value)
    router.replace('/app/overview')
  } catch (e) {
    if (e instanceof ApiError) { fields.value = e.body.fields; error.value = e.body.message } else error.value = 'Could not reach the server.'
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <AuthLayout :title="$t('auth.register')">
    <form novalidate @submit.prevent="submit">
      <p v-if="error" role="alert" class="mt-4 rounded-md border border-error/30 bg-error-soft p-2 text-sm text-error">{{ error }}</p>
      <FormField id="name" v-model="name" :label="$t('auth.name')" autocomplete="name" :errors="fields.display_name" />
      <FormField id="email" v-model="email" :label="$t('auth.email')" type="email" autocomplete="email" :errors="fields.email" />
      <FormField id="password" v-model="password" :label="$t('auth.password')" type="password" autocomplete="new-password" :errors="fields.password" />
      <p class="mt-1 text-xs text-muted">{{ $t('auth.passwordHint') }}</p>
      <Button type="submit" class="mt-6 w-full" :disabled="busy">{{ $t('auth.createAccount') }}</Button>
    </form>
    <p class="mt-4 text-sm text-muted">{{ $t('auth.haveAccount') }} <RouterLink to="/login" class="text-primary hover:underline">{{ $t('auth.login') }}</RouterLink></p>
  </AuthLayout>
</template>
