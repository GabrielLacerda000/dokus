<script setup lang="ts">
import type { ApiError } from '~/api/errors'

/** What the execution screens show while they have no execution. */
defineProps<{ error: ApiError | null }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <section class="page" :aria-busy="!error">
    <ExecutionNotFound v-if="error?.kind === 'not_found'" />
    <EmptyState v-else-if="error" class="sheet" icon="alertCircle" :title="error.title" title-tag="h1">
      {{ error.text }}
      <template #actions><BaseButton icon="refresh" @click="$emit('retry')">Tentar de novo</BaseButton></template>
    </EmptyState>
    <EmptyState v-else class="sheet" icon="loader" title="Carregando execução" title-tag="h1" />
  </section>
</template>
