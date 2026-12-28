<script setup lang="ts">
import type { DocumentType, ExtractedData, FieldDef } from '~~/shared/types/documents'
import { draftValue, isChanged, type Draft, type ItemDraft } from '~/logic/review'

defineProps<{
  documentType: DocumentType
  fields: FieldDef[]
  extracted: ExtractedData
  errors: Record<string, string>
  refused: Record<string, string>
  lineOf: Record<string, number>
  sending: boolean
  changed: boolean
}>()
defineEmits<{ gotoLine: [line: number], approve: [], reject: [] }>()
const draft = defineModel<Draft>('draft', { required: true })

const set = (key: string, value: string | ItemDraft[]) => { draft.value = { ...draft.value, [key]: value } }

const banners = useTemplateRef('banners')
defineExpose({ focusRefusal: () => banners.value?.focusRefusal() })
</script>

<template>
  <BaseSheet id="pane-form" as="section" class="pane-form" title="Campos extraídos" title-id="h-form" aria-labelledby="h-form" role="tabpanel">
    <template #aside><span class="t-caption muted">Edite só o que estiver diferente do original</span></template>
    <ReviewErrors ref="banners" :document-type="documentType" :errors="errors" :refused="refused" />
    <div>
      <template v-for="f in fields" :key="f.key">
        <ReviewItems
          v-if="f.kind === 'items'" :field="f" :model-value="draft[f.key] as ItemDraft[]" :changed="isChanged(f, extracted, draft)"
          :error="refused[f.key] ?? errors[f.key]" :line="lineOf[f.key]" @update:model-value="set(f.key, $event)" @goto-line="line => $emit('gotoLine', line)"
        />
        <ReviewField
          v-else :field="f" :model-value="draft[f.key] as string" :extracted="draftValue(f, extracted[f.key]) as string"
          :error="refused[f.key] ?? errors[f.key]" :line="lineOf[f.key]" @update:model-value="set(f.key, $event)" @goto-line="line => $emit('gotoLine', line)"
        />
      </template>
    </div>
    <div class="form-actions">
      <BaseButton variant="danger" icon="ban" :disabled="sending" @click="$emit('reject')">Rejeitar</BaseButton>
      <span class="hint">{{ changed ? 'Os campos com problema contam como conferidos por você' : 'Sem alterações, os valores são aceitos como estão' }}</span>
      <BaseButton :loading="sending" :disabled="sending" @click="$emit('approve')">{{ sending ? 'Enviando…' : changed ? 'Aprovar com correções' : 'Aprovar sem alterações' }}</BaseButton>
    </div>
  </BaseSheet>
</template>
