<script setup lang="ts">
const model = defineModel<string>({ required: true })
defineProps<{ id: string; label: string; type?: string; autocomplete?: string; errors?: string[] }>()
</script>
<template>
  <div class="mt-4">
    <label :for="id" class="mb-1 block text-sm font-medium">{{ label }}</label>
    <input :id="id" v-model="model" :type="type ?? 'text'" :autocomplete="autocomplete" required :aria-invalid="!!errors?.length" :aria-describedby="errors?.length ? `${id}-err` : undefined"
      class="h-10 w-full rounded-md border border-border-strong bg-surface px-3 text-sm aria-[invalid=true]:border-error" />
    <ul v-if="errors?.length" :id="`${id}-err`" class="mt-1 text-xs text-error"><li v-for="e in errors" :key="e">{{ e }}</li></ul>
  </div>
</template>
