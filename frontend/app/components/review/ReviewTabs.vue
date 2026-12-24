<script setup lang="ts">
defineProps<{ errorCount: number }>()
const tab = defineModel<'original' | 'fields'>({ required: true })

function switchTab() {
  tab.value = tab.value === 'fields' ? 'original' : 'fields'
  nextTick(() => document.getElementById(`tab-${tab.value}`)?.focus())
}
</script>

<template>
  <div class="review-tabs tabs" role="tablist" aria-label="Painéis da revisão" @keydown.left="switchTab" @keydown.right="switchTab">
    <button id="tab-original" type="button" class="tab" role="tab" aria-controls="pane-original" :aria-selected="tab === 'original'" @click="tab = 'original'"><AppIcon name="fileText" /><span>Original</span></button>
    <button id="tab-fields" type="button" class="tab" role="tab" aria-controls="pane-form" :aria-selected="tab === 'fields'" @click="tab = 'fields'"><AppIcon name="pencil" /><span>Campos</span><span v-if="errorCount" class="count">{{ errorCount }}</span></button>
  </div>
</template>
