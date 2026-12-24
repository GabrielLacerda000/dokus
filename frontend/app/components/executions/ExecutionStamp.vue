<script setup lang="ts">
const props = defineProps<{ kind: 'done' | 'reject' | 'fail', at: Date }>()
const STAMPS = {
  done: { word: 'Concluído', icon: 'check' },
  reject: { word: 'Rejeitado', icon: 'ban' },
  fail: { word: 'Falhou', icon: 'alertCircle' },
} as const
const stamp = computed(() => STAMPS[props.kind])
</script>

<template>
  <div class="stamp stamp-in" :class="`stamp--${kind}`" role="img" :aria-label="`Carimbo: ${stamp.word.toLowerCase()} em ${formatDate(at)}`">
    <span class="stamp-row"><AppIcon :name="stamp.icon" /><span class="stamp-word">{{ stamp.word }}</span></span>
    <span class="stamp-sub">{{ formatDateTime(at) }}</span>
  </div>
</template>
