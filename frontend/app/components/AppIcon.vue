<script setup lang="ts">
import type { IconName } from '~/utils/icons'

defineProps<{ name: IconName }>()
</script>

<template>
  <!-- v-html is safe here: the markup comes only from the static icon set -->
  <svg class="od-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" v-html="ICON_PATHS[name]" />
</template>
