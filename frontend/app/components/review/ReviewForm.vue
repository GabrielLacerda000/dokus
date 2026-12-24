<script setup lang="ts">
import type { DocumentRecord, FieldDef } from '~~/shared/types/documents'

defineProps<{
  doc: DocumentRecord
  fields: FieldDef[]
  errors: Record<string, string>
  refused: Record<string, string>
  lineOf: Record<string, number>
  sending: boolean
}>()
defineEmits<{ commit: [key: string], gotoLine: [line: number], approve: [], reject: [] }>()
const draft = defineModel<Record<string, string>>('draft', { required: true })

const banners = useTemplateRef('banners')
defineExpose({ focusRefusal: () => banners.value?.focusRefusal() })
</script>

<template>
  <BaseSheet id="pane-form" as="section" class="pane-form" title="Campos extraídos" title-id="h-form" aria-labelledby="h-form" role="tabpanel">
    <template #aside><span class="t-caption muted">Edite só o que estiver diferente do original</span></template>
    <ReviewErrors ref="banners" :document-type="doc.documentType" :errors="errors" :refused="refused" />
    <div>
      <template v-for="f in fields" :key="f.key">
        <div v-if="isBlockField(f)" class="ro-block">
          <p class="f-label"><span>{{ f.label }}</span><span class="req">somente leitura</span></p>
          <FieldValue :field="f" :value="doc.data[f.key]" />
        </div>
        <ReviewField
          v-else v-model="draft[f.key]!" :field="f" :extracted="String(doc.data[f.key] ?? '')"
          :error="errors[f.key]" :line="lineOf[f.key]" @commit="$emit('commit', f.key)" @goto-line="line => $emit('gotoLine', line)"
        />
      </template>
    </div>
    <div class="form-actions">
      <BaseButton variant="danger" icon="ban" @click="$emit('reject')">Rejeitar</BaseButton>
      <span class="hint">As correções ficam protegidas contra reprocessamento</span>
      <BaseButton :loading="sending" @click="$emit('approve')">{{ sending ? 'Enviando correções…' : 'Aprovar com correções' }}</BaseButton>
    </div>
  </BaseSheet>
</template>
