<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

defineProps<{ doc: DocumentRecord, passed: number, total: number }>()
</script>

<template>
  <dl class="sheet summary">
    <div><dt class="t-label">Tipo</dt><dd class="big">{{ TYPES[doc.documentType].label }}</dd></div>
    <div><dt class="t-label">Validação</dt><dd class="big">{{ passed }} de {{ total }} <span class="t-caption muted">regras</span></dd></div>
    <div><dt class="t-label">Correções humanas</dt><dd class="big">{{ Object.keys(doc.corrections).length }}</dd></div>
  </dl>
</template>
