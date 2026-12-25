<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

defineProps<{ doc: DocumentRecord }>()
</script>

<template>
  <BaseSheet title="Registro">
    <dl class="facts">
      <div><dt>Documento</dt><dd class="mono">{{ doc.id }}</dd></div>
      <div><dt>Execução</dt><dd class="mono">{{ doc.executionId }}</dd></div>
      <div><dt>Enviado em</dt><dd class="mono">{{ formatDateTime(doc.createdAt) }}</dd></div>
      <div><dt>Formato</dt><dd class="mono">{{ doc.extension.toUpperCase() }}</dd></div>
    </dl>
  </BaseSheet>
</template>
