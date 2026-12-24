<script setup lang="ts">
import type { FilterKey } from '~/utils/filters'

const route = useRoute()
const router = useRouter()
const { documents, newestFirst, awaitingReview } = useDocuments()

const type = computed(() => String(route.query.type ?? 'all'))
const status = computed(() => String(route.query.status ?? 'all'))
const title = computed(() => status.value === 'awaiting_review' ? 'Fila de revisão' : 'Documentos')
useHead({ title: () => `${title.value} — Dokus` })

const rows = computed(() => newestFirst.value.filter(d => matchesFilter(d, 'type', type.value) && matchesFilter(d, 'status', status.value)))

const setFilter = (key: FilterKey, value: string) =>
  router.replace({ query: { ...route.query, [key]: value === 'all' ? undefined : value } })

const typeName = computed(() => TYPE_FILTERS.find(f => f[0] === type.value)?.[1])
const statusName = computed(() => STATUS_FILTERS.find(f => f[0] === status.value)?.[1])

const loading = ref(true)
onMounted(() => setTimeout(() => { loading.value = false }, 520))
</script>

<template>
  <section class="page" aria-labelledby="h-list">
    <PageHeader eyebrow="Arquivo" :title="title" title-id="h-list">
      <p class="ink-2">{{ documents.length }} {{ documents.length === 1 ? 'documento' : 'documentos' }} · {{ awaitingReview ? `${awaitingReview} aguardando revisão` : 'nenhum aguardando revisão' }}</p>
      <template #actions>
        <BaseButton to="/" icon="upload">Enviar documento</BaseButton>
      </template>
    </PageHeader>

    <DocumentFilters :documents="documents" :type="type" :status="status" @change="setFilter" />

    <BaseSheet class="list-sheet">
      <DocumentTable v-if="loading" :documents="[]" loading />
      <EmptyState v-else-if="!documents.length" icon="fileText" title="Nenhum documento ainda">
        Quando você enviar um contrato, fatura ou proposta, ele aparece aqui com o tipo e o status da execução.
        <template #actions><BaseButton to="/" icon="upload">Enviar o primeiro documento</BaseButton></template>
      </EmptyState>
      <EmptyState v-else-if="!rows.length && status === 'awaiting_review' && type === 'all'" icon="check" title="Nada para revisar">
        Nenhum documento está esperando revisão. Quando uma validação falhar, ele aparece aqui.
        <template #actions><BaseButton variant="secondary" @click="router.replace({ query: {} })">Ver todos os documentos</BaseButton></template>
      </EmptyState>
      <EmptyState v-else-if="!rows.length" icon="filter" title="Nada com esses filtros">
        Nenhum documento combina o tipo <strong>{{ typeName }}</strong> com o status <strong>{{ statusName }}</strong>. Remova um dos filtros para ver mais resultados.
        <template #actions><BaseButton variant="secondary" @click="router.replace({ query: {} })">Limpar filtros</BaseButton></template>
      </EmptyState>
      <template v-else>
        <DocumentTable :documents="rows" />
        <div class="list-foot"><span>{{ rows.length }} de {{ documents.length }}</span><span>Atualiza sozinha enquanto houver execuções</span></div>
      </template>
    </BaseSheet>
  </section>
</template>
