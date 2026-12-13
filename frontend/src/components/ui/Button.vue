<script setup lang="ts">
import { computed } from 'vue'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const button = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors duration-150 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-on-primary hover:bg-primary-hover',
        secondary: 'border border-border-strong bg-surface text-fg hover:bg-surface-muted',
        ghost: 'text-fg hover:bg-surface-muted',
        destructive: 'bg-error text-white hover:opacity-90 dark:text-canvas',
        link: 'text-primary underline-offset-4 hover:underline px-0 h-auto',
      },
      size: { sm: 'h-8 px-3', md: 'h-9 px-4', icon: 'size-9', 'icon-sm': 'size-8' },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)
type Props = { variant?: VariantProps<typeof button>['variant']; size?: VariantProps<typeof button>['size']; as?: string; class?: string; type?: 'button' | 'submit' }
const props = withDefaults(defineProps<Props>(), { as: 'button', type: 'button' })
const classes = computed(() => cn(button({ variant: props.variant, size: props.size }), props.class))
</script>

<template>
  <component :is="as" :type="as === 'button' ? type : undefined" :class="classes"><slot /></component>
</template>
