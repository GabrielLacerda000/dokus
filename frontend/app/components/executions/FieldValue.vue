<script setup lang="ts">
import type { FieldDef, FieldValue, LineItem } from '~~/shared/types/documents'

const props = defineProps<{ field: FieldDef, value?: FieldValue }>()
const items = computed(() => props.field.kind === 'items' ? (props.value ?? []) as LineItem[] : [])
const clauses = computed(() => props.field.kind === 'list' ? (props.value ?? []) as string[] : [])
const sum = computed(() => items.value.reduce((a, i) => a + i.quantity * i.unitPrice, 0))
</script>

<template>
  <table v-if="field.kind === 'items'" class="items">
    <thead><tr><th scope="col">Descrição</th><th scope="col" class="num">Qtd.</th><th scope="col" class="num">Unitário</th><th scope="col" class="num">Total</th></tr></thead>
    <tbody>
      <tr v-for="i in items" :key="i.description">
        <td>{{ i.description }}</td><td class="num">{{ i.quantity }}</td><td class="num">{{ formatMoney(i.unitPrice) }}</td><td class="num">{{ formatMoney(i.quantity * i.unitPrice) }}</td>
      </tr>
    </tbody>
    <tfoot><tr><td colspan="3">Soma dos itens</td><td class="num">{{ formatMoney(sum) }}</td></tr></tfoot>
  </table>
  <ol v-else-if="field.kind === 'list'" class="clauses">
    <li v-for="c in clauses" :key="c"><span>{{ c }}</span></li>
  </ol>
  <span v-else-if="!String(value ?? '').trim()" class="xf-value is-empty">Não encontrado</span>
  <span v-else class="xf-value" :class="{ 'is-prose': field.kind === 'prose' }">{{ value }}</span>
</template>
