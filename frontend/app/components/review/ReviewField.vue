<script setup lang="ts">
import type { FieldDef } from '~~/shared/types/documents'

const props = defineProps<{ field: FieldDef, extracted: string, error?: string, line?: number }>()
const emit = defineEmits<{ gotoLine: [line: number] }>()
const model = defineModel<string>({ required: true })

const hints: Record<string, string> = { tax_id: 'CNPJ ou CPF', date: 'dd/mm/aaaa', money: 'R$ 0.000,00', list: 'um por linha' }
const hint = computed(() => hints[props.field.kind])
const multiline = computed(() => props.field.kind === 'prose' || props.field.kind === 'list')
</script>

<template>
  <div class="f-row">
    <label class="f-label" :for="`f-${field.key}`">
      <span>{{ field.label }}</span>
      <span v-if="model !== extracted" class="f-changed"><AppIcon name="pencil" />alterado por você</span>
    </label>
    <component
      :is="multiline ? 'textarea' : 'input'"
      :id="`f-${field.key}`"
      :type="multiline ? undefined : 'text'"
      :class="multiline ? 'f-textarea' : 'f-input'"
      :value="model"
      :inputmode="field.kind === 'date' ? 'numeric' : undefined"
      :aria-describedby="error ? `help-${field.key} err-${field.key}` : `help-${field.key}`"
      :aria-invalid="!!error"
      autocomplete="off"
      spellcheck="false"
      @input="model = ($event.target as HTMLInputElement).value"
    />
    <p :id="`help-${field.key}`" class="f-help">
      Extraído: <b>{{ extracted || '—' }}</b><template v-if="hint"> · formato {{ hint }}</template><template v-if="line"> · <button type="button" class="linklike" @click="emit('gotoLine', line)">ver linha {{ line }}</button></template>
    </p>
    <p v-if="error" :id="`err-${field.key}`" class="f-error"><AppIcon name="alertCircle" /><span>{{ error }}</span></p>
  </div>
</template>
