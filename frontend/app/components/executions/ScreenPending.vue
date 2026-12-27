<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

/** Stands in for the result, review and record screens until they read the API (#27 to #29). */
defineProps<{ doc: DocumentRecord }>()
</script>

<template>
  <section class="page">
    <BackCrumb />
    <EmptyState class="sheet" icon="clock" title="Tela ainda não disponível" title-tag="h1">
      Os detalhes de <strong>{{ doc.filename }}</strong> ainda não são exibidos aqui. O status da execução continua na tela dela.
      <template #actions><BaseButton :to="`/executions/${doc.executionId}`" variant="secondary">Ver execução</BaseButton></template>
    </EmptyState>
  </section>
</template>
