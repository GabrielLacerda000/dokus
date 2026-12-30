<script setup lang="ts">
import { explainFailure } from '~/logic/explain'

const execution = useExecution()
const { doc, error, reload } = execution
useDetail(execution, ['failed', 'rejected'])
useHead({ title: () => `Registro final · ${doc.value?.filename ?? ''} — Dokus` })

const rejected = computed(() => doc.value?.status === 'rejected')
const failure = computed(() => explainFailure(doc.value?.error))
const errorType = computed(() => doc.value?.error?.split(':')[0])
const { busy, budgetExhausted, reprocess } = useReprocess()
const { load: loadLimits } = useLimits()
onMounted(loadLimits)
</script>

<template>
  <ExecutionFallback v-if="!doc || (doc.status !== 'failed' && !rejected)" :error="error" @retry="reload" />
  <section v-else class="page" aria-labelledby="h-fin">
    <BackCrumb />
    <BaseSheet as="article" ruler="top">
      <div class="final-card">
        <PageHeader as="div" eyebrow="Registro final" :code="shortId(doc.executionId)" :title="doc.filename" title-id="h-fin" variant="doc">
          <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
          <p v-if="rejected" class="ink-2 mt-2" style="max-width: 60ch">Uma pessoa revisou este documento e decidiu não aproveitar os dados extraídos. Nada foi gravado como resultado.</p>
        </PageHeader>
        <ExecutionStamp :kind="rejected ? 'reject' : 'fail'" :at="doc.finishedAt ?? doc.createdAt" />
      </div>

      <div v-if="rejected" class="sheet-body" style="padding-top: 0">
        <p class="t-label" style="margin-bottom: 8px">Motivo registrado</p>
        <blockquote v-if="doc.rejectionReason" class="quote">“{{ doc.rejectionReason }}”</blockquote>
        <p v-else class="ink-2">Nenhum motivo foi registrado.</p>
      </div>

      <div v-else class="sheet-body od-stack" style="--od-gap: 24px; padding-top: 0">
        <AppBanner tone="danger" icon="alertCircle" title="A execução falhou">
          <p class="banner-text">{{ failure.message }}</p>
          <p class="banner-text"><template v-if="errorType">Código: <span class="code-chip">{{ errorType }}</span> · </template>execução <span class="mono">{{ doc.executionId }}</span></p>
        </AppBanner>
        <div class="od-stack">
          <p class="t-label">O que fazer</p>
          <p>{{ failure.todo }}</p>
        </div>
      </div>
    </BaseSheet>
    <BudgetNotice />
    <div class="badges">
      <BaseButton icon="refresh" :loading="busy" :disabled="busy || budgetExhausted" @click="reprocess(doc.id)">Reprocessar documento</BaseButton>
      <BaseButton to="/" variant="secondary" icon="upload">Enviar outro arquivo</BaseButton>
      <BaseButton :to="`/executions/${doc.executionId}`" variant="ghost" icon="clock">Ver execução</BaseButton>
    </div>
  </section>
</template>
