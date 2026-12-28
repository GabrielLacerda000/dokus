<script setup lang="ts">
import type { Evidence, FieldDef, FieldValue } from '~~/shared/types/documents'

defineProps<{ field: FieldDef, value?: FieldValue, evidence: Evidence[], human: boolean }>()
</script>

<template>
  <div class="xf" :class="{ 'xf--corrected': human }">
    <span class="xf-label">{{ field.label }}<span v-if="human" class="sr-only"> (informado por humano)</span></span>
    <div><FieldValue :field="field" :value="value" /></div>
    <p v-if="human" class="xf-note"><AppIcon name="pencil" /><span>Informado ou conferido por quem revisou.</span></p>
    <p v-for="(e, n) in evidence" :key="n" class="xf-note"><AppIcon name="fileText" /><span>“{{ e.quote }}” · página {{ e.page }}</span></p>
  </div>
</template>
