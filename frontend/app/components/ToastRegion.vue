<script setup lang="ts">
const { toasts, dismiss } = useToasts()
</script>

<template>
  <TransitionGroup tag="div" name="toast" class="toast-region" aria-live="polite">
    <div v-for="t in toasts" :key="t.id" class="toast" :data-tone="t.tone" :role="t.tone === 'danger' ? 'alert' : 'status'">
      <AppIcon :name="t.icon" />
      <div class="toast-body">
        <p class="toast-title">{{ t.title }}</p>
        <p v-if="t.text" class="od-truncate">{{ t.text }}</p>
        <p v-if="t.action">
          <button type="button" class="linklike" style="color: inherit" @click="dismiss(t.id); t.action.run()">{{ t.action.label }}</button>
        </p>
      </div>
      <button type="button" class="toast-close" aria-label="Fechar aviso" @click="dismiss(t.id)"><AppIcon name="x" /></button>
    </div>
  </TransitionGroup>
</template>
