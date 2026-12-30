<script setup lang="ts">
import { messageFor } from '~/api/messages'

const { title, text } = messageFor('execution_not_found')
</script>

<template>
  <EmptyState class="sheet" icon="question" :title="title" title-tag="h1">
    {{ text }}
    <template #actions><BaseButton to="/documents" variant="secondary">Ver documentos</BaseButton></template>
  </EmptyState>
</template>
