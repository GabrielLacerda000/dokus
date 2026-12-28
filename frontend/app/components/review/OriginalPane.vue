<script setup lang="ts">
import type { Line } from '~/logic/original'

const props = defineProps<{ lines: Line[], extension: string, target?: number | null }>()
const paged = computed(() => (props.lines.at(-1)?.page ?? 1) > 1)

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
        <li v-for="(line, n) in lines" :key="n" :class="{ 'is-blank': !line.segments.length, 'is-target': target === n + 1 }">
          <span v-if="line.segments.length">
            <span v-if="paged && lines[n - 1]?.page !== line.page" class="t-label">página {{ line.page }} · </span>
            <template v-for="(s, i) in line.segments" :key="i"><mark v-if="s.marked">{{ s.text }}</mark><template v-else>{{ s.text }}</template></template>
          </span>
        </li>
      </ol>
    </div>
  </BaseSheet>
</template>
