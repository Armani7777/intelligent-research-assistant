<script setup lang="ts">
import { useThemeStore } from '@/lib/theme'
import Toaster from '@/components/ui/Toaster.vue'
useThemeStore()
</script>
<template>
  <RouterView />
  <Toaster />
</template>
