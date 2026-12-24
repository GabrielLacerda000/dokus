<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import type { IconName } from '~/utils/icons'

const props = withDefaults(defineProps<{
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost'
  /** Renders a link instead of a button. */
  to?: RouteLocationRaw
  icon?: IconName
  block?: boolean
  /** Pass a boolean on buttons that can be busy; it reserves the spinner. */
  loading?: boolean
}>(), { variant: 'primary', to: undefined, icon: undefined, loading: undefined })

const link = resolveComponent('NuxtLink')
const wraps = computed(() => !!props.icon || props.loading !== undefined)
</script>

<template>
  <component
    :is="to ? link : 'button'"
    :to="to"
    :type="to ? undefined : 'button'"
    class="btn"
    :class="[`btn-${variant}`, { 'btn-block': block, 'is-loading': loading }]"
    :aria-busy="loading === undefined ? undefined : loading"
  >
    <AppIcon v-if="loading !== undefined" name="loader" class="btn-spin" />
    <AppIcon v-if="icon" :name="icon" />
    <span v-if="wraps && $slots.default"><slot /></span>
    <slot v-else />
  </component>
</template>
