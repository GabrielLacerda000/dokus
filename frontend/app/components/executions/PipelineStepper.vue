<script setup lang="ts">
import type { Step } from '~~/shared/types/documents'

defineProps<{ steps: Step[] }>()
</script>

<template>
  <ol class="stepper" aria-label="Etapas do pipeline">
    <li v-for="s in steps" :key="s.key" class="step" :data-state="s.state">
      <span class="step-node"><AppIcon :name="STEP_ICONS[s.state]" /></span>
      <div class="step-body">
        <p class="step-title">{{ STEP_LABELS[s.key] }}</p>
        <p class="step-state"><span class="sr-only">Estado: </span>{{ STEP_STATE_LABELS[s.state] }}</p>
      </div>
    </li>
  </ol>
</template>
