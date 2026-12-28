<script setup lang="ts">
import type { FieldDef, FieldValue, LineItem } from '~~/shared/types/documents'
import { displayValue, itemsTotal } from '~/logic/fields'

const props = defineProps<{ field: FieldDef, value?: FieldValue }>()
const items = computed(() => props.field.kind === 'items' ? (props.value ?? []) as LineItem[] : [])
const entries = computed(() => props.field.kind === 'list' ? (props.value ?? []) as string[] : [])
const empty = computed(() => Array.isArray(props.value) ? !props.value.length : !String(props.value ?? '').trim())
</script>

<template>
  <span v-if="empty" class="xf-value is-empty">Não encontrado</span>
  <table v-else-if="field.kind === 'items'" class="items">
    <thead><tr><th scope="col">Descrição</th><th scope="col" class="num">Valor</th></tr></thead>
    <tbody>
      <tr v-for="(item, n) in items" :key="n">
        <td>{{ item.description ?? '—' }}</td><td class="num">{{ displayValue('money', item.amount) || '—' }}</td>
      </tr>
    </tbody>
    <tfoot><tr><td>Soma dos itens</td><td class="num">{{ formatMoney(itemsTotal(items)) }}</td></tr></tfoot>
  </table>
  <ol v-else-if="field.kind === 'list'" class="clauses">
    <li v-for="(entry, n) in entries" :key="n"><span>{{ entry }}</span></li>
  </ol>
  <span v-else class="xf-value" :class="{ 'is-prose': field.kind === 'prose' }">{{ displayValue(field.kind, value) }}</span>
</template>
