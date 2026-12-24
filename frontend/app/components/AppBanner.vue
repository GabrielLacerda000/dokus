<script setup lang="ts">
import type { IconName } from '~/utils/icons'

defineProps<{ tone: 'danger' | 'warning' | 'progress', icon: IconName, title: string }>()
</script>

<template>
  <div class="banner" :data-tone="tone">
    <AppIcon :name="icon" />
    <div class="banner-body">
      <p class="banner-title">{{ title }} <slot name="title" /></p>
      <slot />
    </div>
  </div>
</template>
