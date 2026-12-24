<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'
import type { FilterKey } from '~/utils/filters'

const props = defineProps<{ documents: DocumentRecord[], type: string, status: string }>()
defineEmits<{ change: [key: FilterKey, value: string] }>()

const count = (key: FilterKey, value: string) => props.documents.filter(d => matchesFilter(d, key, value)).length

const groups = computed(() => [
  { key: 'type' as const, label: 'Tipo', options: TYPE_FILTERS, selected: props.type },
  { key: 'status' as const, label: 'Status', options: STATUS_FILTERS, selected: props.status },
])
</script>

<template>
  <div class="filters">
    <div v-for="g in groups" :key="g.key" class="filter-group" role="group" :aria-labelledby="`fl-${g.key}`">
      <span :id="`fl-${g.key}`" class="t-label">{{ g.label }}</span>
      <div class="filter-chips">
        <button v-for="[value, label] in g.options" :key="value" type="button" class="chip" :aria-pressed="g.selected === value" @click="$emit('change', g.key, value)">
          <AppIcon name="check" /><span>{{ label }}</span><span class="count">{{ count(g.key, value) }}</span>
        </button>
      </div>
    </div>
  </div>
</template>
