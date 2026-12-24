<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

const props = defineProps<{ doc: DocumentRecord }>()
const tries = computed(() => props.doc.steps.some(s => s.key === 'retry') ? 2 : 1)
</script>

<template>
  <BaseSheet title="Registro">
    <dl class="facts">
      <div><dt>Documento</dt><dd class="mono">{{ doc.id }}</dd></div>
      <div><dt>Execução</dt><dd class="mono">{{ doc.executionId }}</dd></div>
      <div><dt>Enviado em</dt><dd class="mono">{{ formatDateTime(doc.createdAt) }}</dd></div>
      <div><dt>Tamanho</dt><dd class="mono">{{ formatSize(doc.size) }} · {{ doc.extension.toUpperCase() }}</dd></div>
      <div><dt>Tentativas</dt><dd class="mono">{{ tries }} de 2</dd></div>
    </dl>
  </BaseSheet>
</template>
