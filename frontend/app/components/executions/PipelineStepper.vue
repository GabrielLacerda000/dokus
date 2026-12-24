<script setup lang="ts">
import type { Step } from '~~/shared/types/documents'

defineProps<{ steps: Step[] }>()
</script>

<template>
  <ol class="stepper" aria-label="Etapas do pipeline">
    <li v-for="s in steps" :key="s.key" class="step" :class="{ 'is-new': s.isNew }" :data-state="s.state" :data-kind="s.key === 'retry' ? 'retry' : undefined">
      <span class="step-node"><AppIcon :name="STEP_ICONS[s.state]" /></span>
      <div class="step-body">
        <p class="step-title">{{ STEP_LABELS[s.key] }} <span v-if="s.key === 'retry'" class="step-tag">automática</span></p>
        <p class="step-state"><span class="sr-only">Estado: </span>{{ stepStateLabel(s) }}</p>
        <p v-if="s.note && s.state !== 'skipped'" class="step-note">{{ s.note }}</p>
      </div>
      <span class="step-time"><span class="sr-only">Horário: </span>{{ s.at ? formatTime(s.at) : '—' }}<template v-if="s.at && s.durationMs"> · {{ formatDuration(s.durationMs) }}</template></span>
    </li>
  </ol>
</template>
