<script setup lang="ts">
withDefaults(defineProps<{
  as?: 'div' | 'article' | 'section' | 'aside'
  title?: string
  titleId?: string
  /** `top` sits above the header, `below` under it. */
  ruler?: 'top' | 'below'
}>(), { as: 'div', title: undefined, titleId: undefined, ruler: undefined })
</script>

<template>
  <component :is="as" class="sheet">
    <div v-if="ruler === 'top'" class="ruler" aria-hidden="true" />
    <div v-if="title" class="sheet-head">
      <h2 :id="titleId" class="t-sub">{{ title }}</h2>
      <slot name="aside" />
    </div>
    <div v-if="ruler === 'below'" class="ruler" aria-hidden="true" />
    <slot />
  </component>
</template>
