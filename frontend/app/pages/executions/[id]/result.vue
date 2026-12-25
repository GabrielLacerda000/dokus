<script setup lang="ts">
import { validate } from '~/mocks/validate'

const { doc, error: loadError, reload } = useExecution()
watch(() => doc.value?.status, (status) => {
  if (status && status !== 'completed') navigateTo(executionPath(doc.value!), { replace: true })
}, { immediate: true })
useHead({ title: () => `Resultado · ${doc.value?.filename ?? ''} — Dokus` })

const fields = computed(() => doc.value ? SCHEMAS[doc.value.documentType] : [])
const rules = computed(() => doc.value ? validate(doc.value.documentType, doc.value.data).rules : [])
const passed = computed(() => rules.value.filter(r => r.ok).length)
const corrections = computed(() => Object.keys(doc.value?.corrections ?? {}).length)

const flashing = ref(false)
function flash() {
  flashing.value = true
  setTimeout(() => { flashing.value = false }, 900)
}
</script>

<template>
  <ExecutionFallback v-if="!doc" :error="loadError" @retry="reload" />
  <ScreenPending v-else-if="!Object.keys(doc.data).length" :doc="doc" />
  <section v-else class="page" aria-labelledby="h-res">
    <BackCrumb />
    <header class="result-head">
      <PageHeader as="div" eyebrow="Resultado" :code="doc.id" :title="doc.filename" title-id="h-res" variant="doc">
        <template #badges>
          <TypeBadge :doc="doc" /><StatusBadge :status="doc.status" />
          <span v-if="corrections" class="badge-status" data-tone="annot"><AppIcon name="pencil" />Aprovado com {{ corrections }} {{ corrections === 1 ? 'correção' : 'correções' }}</span>
          <span v-else-if="fields.length" class="badge-status" data-tone="success"><AppIcon name="check" />Validação aprovada</span>
        </template>
      </PageHeader>
      <ExecutionStamp kind="done" :at="doc.finishedAt ?? doc.createdAt" />
    </header>

    <ResultSummary :doc="doc" :passed="passed" :total="rules.length" />

    <div class="result-grid">
      <BaseSheet as="article" ruler="top" title="Dados extraídos" title-id="h-data" aria-labelledby="h-data">
        <template #aside>
          <p class="legend"><span><span class="sw" aria-hidden="true" />Extraído pela IA</span><span><span class="sw corr" aria-hidden="true" />Corrigido por humano ✎</span></p>
        </template>
        <p v-if="!fields.length" class="sheet-body ink-2">O documento não é um contrato, uma fatura nem uma proposta comercial. Nenhum campo foi extraído.</p>
        <ExtractedField v-for="f in fields" :key="f.key" :field="f" :doc="doc" :class="{ flash: flashing && !doc.corrections[f.key] }" />
      </BaseSheet>
      <aside class="aside">
        <ValidationRules v-if="rules.length" :rules="rules" />
        <ResultActions :doc="doc" @reprocessed="flash" />
      </aside>
    </div>
  </section>
</template>
