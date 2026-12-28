<script setup lang="ts">
import type { ExecutionResult } from '~~/shared/types/documents'

const props = defineProps<{ result: ExecutionResult }>()
const filled = computed(() => SCHEMAS[props.result.documentType].filter((f) => {
  const value = props.result.fields[f.key]
  return Array.isArray(value) ? value.length : value != null && value !== ''
}).length)
</script>

<template>
  <dl class="sheet summary">
    <div><dt class="t-label">Tipo</dt><dd class="big">{{ TYPES[result.documentType].label }}</dd></div>
    <div><dt class="t-label">Campos preenchidos</dt><dd class="big">{{ filled }} de {{ SCHEMAS[result.documentType].length }}</dd></div>
    <div><dt class="t-label">Informados por humano</dt><dd class="big">{{ result.humanFields.length }}</dd></div>
  </dl>
</template>
