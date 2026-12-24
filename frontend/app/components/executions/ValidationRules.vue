<script setup lang="ts">
defineProps<{ rules: { label: string, ok: boolean }[] }>()
</script>

<template>
  <BaseSheet title="Regras de validação">
    <div class="sheet-body">
      <ul class="rules">
        <li v-for="r in rules" :key="r.label">
          <AppIcon :name="r.ok ? 'check' : 'x'" :class="r.ok ? 'ok' : 'bad'" />
          <span>{{ r.label }}<span class="sr-only">: {{ r.ok ? 'aprovada' : 'reprovada' }}</span></span>
        </li>
      </ul>
    </div>
  </BaseSheet>
</template>
