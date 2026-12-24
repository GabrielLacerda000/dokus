<script setup lang="ts">
import type { IconName } from '~/utils/icons'

defineProps<{ variant: 'side' | 'bottom' }>()
const route = useRoute()
const { awaitingReview } = useDocuments()

const current = computed(() => {
  if (route.path === '/') return 'upload'
  if (route.query.status === 'awaiting_review' || route.path.endsWith('/review')) return 'queue'
  return 'list'
})

const items = computed<{ id: string, to: string, label: string, short: string, icon: IconName, count: number }[]>(() => [
  { id: 'upload', to: '/', label: 'Enviar documento', short: 'Enviar', icon: 'upload', count: 0 },
  { id: 'list', to: '/documents', label: 'Documentos', short: 'Documentos', icon: 'list', count: 0 },
  { id: 'queue', to: '/documents?status=awaiting_review', label: 'Fila de revisão', short: 'Revisão', icon: 'user', count: awaitingReview.value },
])
</script>

<template>
  <nav :class="variant === 'side' ? 'nav' : 'bottomnav'" aria-label="Navegação principal">
    <NuxtLink v-for="item in items" :key="item.id" v-slot="{ href, navigate }" :to="item.to" custom>
      <a :href="href ?? undefined" :class="variant === 'side' ? 'nav-item' : 'bn-item'" :aria-current="current === item.id ? 'page' : undefined" @click="navigate">
        <AppIcon :name="item.icon" />
        <span>{{ variant === 'side' ? item.label : item.short }}</span>
        <span v-if="item.count" class="count" :aria-label="`${item.count} aguardando`">{{ item.count }}</span>
      </a>
    </NuxtLink>
  </nav>
</template>
