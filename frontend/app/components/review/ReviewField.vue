<script setup lang="ts">
import type { FieldDef } from '~~/shared/types/documents'

const props = defineProps<{ field: FieldDef, extracted: string, error?: string, line?: number }>()
const emit = defineEmits<{ commit: [], gotoLine: [line: number] }>()
const model = defineModel<string>({ required: true })

const hints: Record<string, string> = { cnpj: '00.000.000/0000-00', date: 'dd/mm/aaaa', money: 'R$ 0.000,00' }
const hint = computed(() => hints[props.field.kind])

function onEnter() {
  if (props.field.kind !== 'prose') emit('commit')
}
</script>

<template>
  <div class="f-row">
    <label class="f-label" :for="`f-${field.key}`">
      <span>{{ field.label }}</span>
      <span v-if="model !== extracted" class="f-changed"><AppIcon name="pencil" />alterado por você</span>
    </label>
    <component
      :is="field.kind === 'prose' ? 'textarea' : 'input'"
      :id="`f-${field.key}`"
      :type="field.kind === 'prose' ? undefined : 'text'"
      :class="field.kind === 'prose' ? 'f-textarea' : 'f-input'"
      :value="model"
      :inputmode="field.kind === 'date' ? 'numeric' : undefined"
      :aria-describedby="`help-${field.key} err-${field.key}`"
      :aria-invalid="!!error"
      autocomplete="off"
      spellcheck="false"
      @input="model = ($event.target as HTMLInputElement).value"
      @blur="emit('commit')"
      @keydown.enter="onEnter"
    />
    <p :id="`help-${field.key}`" class="f-help">
      Extraído: <b>{{ extracted || '—' }}</b><template v-if="hint"> · formato {{ hint }}</template><template v-if="line"> · <button type="button" class="linklike" @click="emit('gotoLine', line)">ver linha {{ line }}</button></template>
    </p>
    <p v-if="error" :id="`err-${field.key}`" class="f-error"><AppIcon name="alertCircle" /><span>{{ error }}</span></p>
  </div>
</template>
