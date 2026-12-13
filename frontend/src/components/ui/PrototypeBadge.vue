<script setup lang="ts">
import { FlaskConical } from 'lucide-vue-next'
import Badge from './Badge.vue'
</script>
<template>
  <Badge tone="warning" :title="$t('app.prototypeHint')" data-testid="prototype-badge"><FlaskConical />{{ $t('app.prototype') }}</Badge>
</template>
