<script setup lang="ts">
import type { FieldDef } from '~~/shared/types/documents'
import type { ItemDraft } from '~/logic/review'

defineProps<{ field: FieldDef, changed: boolean, error?: string, line?: number }>()
const emit = defineEmits<{ gotoLine: [line: number] }>()
const items = defineModel<ItemDraft[]>({ required: true })

const set = (index: number, part: Partial<ItemDraft>) => {
  items.value = items.value.map((item, n) => n === index ? { ...item, ...part } : item)
}
const remove = (index: number) => { items.value = items.value.filter((_, n) => n !== index) }
const add = () => { items.value = [...items.value, { description: '', amount: '' }] }
const typed = (event: Event) => (event.target as HTMLInputElement).value
</script>

<template>
  <div class="f-row" role="group" :aria-labelledby="`label-${field.key}`">
    <p :id="`label-${field.key}`" class="f-label">
      <span>{{ field.label }}</span>
      <span v-if="changed" class="f-changed"><AppIcon name="pencil" />alterado por você</span>
    </p>
    <div v-for="(item, n) in items" :key="n" class="flex gap-2">
      <input
        :id="n === 0 ? `f-${field.key}` : undefined" type="text" class="f-input min-w-0 flex-[2]" :value="item.description"
        :aria-label="`Descrição do item ${n + 1}`" :aria-invalid="!!error" autocomplete="off" @input="set(n, { description: typed($event) })"
      >
      <input
        type="text" class="f-input min-w-0 flex-1" :value="item.amount" :aria-label="`Valor do item ${n + 1}`"
        :aria-invalid="!!error" autocomplete="off" @input="set(n, { amount: typed($event) })"
      >
      <button type="button" class="btn btn-ghost btn-icon" :aria-label="`Remover item ${n + 1}`" @click="remove(n)"><AppIcon name="x" /></button>
    </div>
    <p class="f-help">
      <button :id="items.length ? undefined : `f-${field.key}`" type="button" class="linklike" @click="add">adicionar item</button><template v-if="line"> · <button type="button" class="linklike" @click="emit('gotoLine', line)">ver linha {{ line }}</button></template>
    </p>
    <p v-if="error" class="f-error"><AppIcon name="alertCircle" /><span>{{ error }}</span></p>
  </div>
</template>
