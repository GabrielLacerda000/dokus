<script setup lang="ts">
import type { DocumentRecord, FieldDef } from '~~/shared/types/documents'

const props = defineProps<{ field: FieldDef, doc: DocumentRecord, showErrors?: boolean }>()
const correction = computed(() => props.doc.corrections[props.field.key])
const error = computed(() => props.showErrors ? props.doc.errors[props.field.key] : undefined)
</script>

<template>
  <div class="xf" :class="correction ? 'xf--corrected' : error ? 'xf--error' : ''">
    <span class="xf-label">{{ field.label }}<span v-if="correction" class="sr-only"> (corrigido por humano)</span></span>
    <div><FieldValue :field="field" :value="doc.data[field.key]" /></div>
    <div v-if="correction" class="xf-note">
      <AppIcon name="pencil" />
      <div class="od-stack" style="--od-gap: 2px">
        <span>Corrigido por {{ correction.by }} em {{ formatDateTime(correction.at) }}</span>
        <span>Extraído pela IA: <span class="xf-was">{{ correction.was }}</span></span>
        <span><AppIcon name="lock" /> Protegido: reprocessar não sobrescreve este valor.</span>
      </div>
    </div>
    <p v-else-if="error" class="xf-note"><AppIcon name="alertCircle" /><span>{{ error }}</span></p>
  </div>
</template>
