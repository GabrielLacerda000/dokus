<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

defineProps<{ doc: DocumentRecord }>()
</script>

<template>
  <span v-if="!doc.classified" class="badge-type" data-type="unknown"><span class="code" aria-hidden="true">···</span>{{ isInProgress(doc) ? 'Classificando' : 'Sem tipo' }}</span>
  <span v-else class="badge-type" :data-type="doc.documentType"><span class="code" aria-hidden="true">{{ TYPES[doc.documentType].code }}</span>{{ TYPES[doc.documentType].label }}</span>
</template>
