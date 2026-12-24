<script setup lang="ts">
import type { ExecutionStatus } from '~~/shared/types/documents'

defineProps<{ status: ExecutionStatus }>()
</script>

<template>
  <span class="badge-status" :data-tone="STATUSES[status].tone">
    <AppIcon :name="STATUSES[status].icon" :class="{ spin: status === 'running' }" />{{ STATUSES[status].label }}
  </span>
</template>
