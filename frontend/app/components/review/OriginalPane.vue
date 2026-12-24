<script setup lang="ts">
const props = defineProps<{ lines: string[], extension: string, target?: number | null }>()

// `[[field:quote]]` becomes a highlight; split() alternates text, key, quote.
const parsed = computed(() => props.lines.map((line) => {
  const parts = line.split(/\[\[(\w+):([^\]]*)\]\]/)
  const segments: { text: string, marked: boolean }[] = []
  for (let i = 0; i < parts.length; i += 3) {
    if (parts[i]) segments.push({ text: parts[i]!, marked: false })
    if (i + 1 < parts.length) segments.push({ text: parts[i + 2]!, marked: true })
  }
  return { segments, blank: !line, heading: /^(CLÁUSULA|CONTRATO|ELÉTRICA)/.test(line) }
}))

const list = useTemplateRef('list')
function scrollTo(line: number) {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  list.value?.children[line - 1]?.scrollIntoView({ block: 'center', behavior: reduced ? 'auto' : 'smooth' })
}
defineExpose({ scrollTo })
</script>

<template>
  <BaseSheet id="pane-original" as="section" class="pane-original" title="Original" title-id="h-orig" ruler="below" aria-labelledby="h-orig" role="tabpanel">
    <template #aside><span class="t-caption muted mono">{{ extension.toUpperCase() }} · texto extraído · {{ lines.length }} linhas</span></template>
    <div class="orig-scroll" tabindex="0" aria-label="Texto original do documento">
      <ol ref="list" class="orig-lines">
        <li v-for="(line, n) in parsed" :key="n" :class="{ 'is-blank': line.blank, 'is-heading': line.heading, 'is-target': target === n + 1 }">
          <span v-if="!line.blank"><template v-for="(s, i) in line.segments" :key="i"><mark v-if="s.marked">{{ s.text }}</mark><template v-else>{{ s.text }}</template></template></span>
        </li>
      </ol>
    </div>
  </BaseSheet>
</template>
