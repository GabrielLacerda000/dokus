<script setup lang="ts">
import type { IconName } from '~/utils/icons'

withDefaults(defineProps<{ icon: IconName, title: string, titleTag?: 'h1' | 'h2' }>(), { titleTag: 'h2' })
</script>

<template>
  <div class="empty">
    <span class="glyph"><AppIcon :name="icon" /></span>
    <component :is="titleTag" class="t-section">{{ title }}</component>
    <p><slot /></p>
    <slot name="actions" />
  </div>
</template>
