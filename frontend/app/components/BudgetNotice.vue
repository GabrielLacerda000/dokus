<script setup lang="ts">
import { messageFor } from '~/api/messages'

// Says why upload, samples or reprocessing are disabled; the screen loads the limits.
const { budgetExhausted } = useLimits()
const notice = messageFor('usage_budget_exhausted')
</script>

<template>
  <AppBanner v-if="budgetExhausted" tone="warning" icon="alert" :title="notice.title" role="status">
    <p class="banner-text">{{ notice.text }}</p>
  </AppBanner>
</template>
