<script setup lang="ts">
withDefaults(defineProps<{
  eyebrow: string
  /** Identifier shown after the eyebrow, in mono. */
  code?: string
  title: string
  titleId: string
  /** `doc` is for file names, which need to wrap anywhere. */
  variant?: 'screen' | 'doc'
  as?: 'header' | 'div'
}>(), { code: undefined, variant: 'screen', as: 'header' })
</script>

<template>
  <component :is="as" class="page-head">
    <component :is="$slots.actions ? 'div' : PassThrough" class="head-row">
      <component :is="$slots.actions ? 'div' : PassThrough" class="od-stack">
        <p class="t-label">{{ eyebrow }}<template v-if="code"> · <span class="mono">{{ code }}</span></template></p>
        <h1 :id="titleId" :class="variant === 'doc' ? 'doc-title' : 't-title'">{{ title }}</h1>
        <div v-if="$slots.badges" class="badges"><slot name="badges" /></div>
        <slot />
      </component>
      <slot name="actions" />
    </component>
  </component>
</template>

<script lang="ts">
// Renders only its children, for the layout that needs no wrapper.
const PassThrough = defineComponent({ inheritAttrs: false, setup: (_, { slots }) => () => slots.default?.() })
</script>
