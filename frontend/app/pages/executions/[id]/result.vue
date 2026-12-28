<script setup lang="ts">
import { explainIssues } from '~/logic/explain'

const execution = useExecution()
const { doc, error: loadError, reload } = execution
const { data: result, error: detailError, load } = useDetail(execution, ['completed'], api.getResult)
useHead({ title: () => `Resultado · ${doc.value?.filename ?? ''} — Dokus` })

const fields = computed(() => result.value ? SCHEMAS[result.value.documentType] : [])
const corrections = computed(() => result.value?.humanFields.length ?? 0)
const accepted = computed(() => explainIssues(result.value?.issues ?? []))
const hasAccepted = computed(() => Object.keys(accepted.value).length > 0)
const evidenceOf = (key: string) => result.value?.evidence.filter(e => e.field === key) ?? []
const retry = () => doc.value ? load() : reload()
</script>

<template>
  <ExecutionFallback v-if="!doc || !result" :error="loadError ?? detailError" @retry="retry" />
  <section v-else class="page" aria-labelledby="h-res">
    <BackCrumb />
    <header class="result-head">
      <PageHeader as="div" eyebrow="Resultado" :code="shortId(doc.executionId)" :title="doc.filename" title-id="h-res" variant="doc">
        <template #badges>
          <TypeBadge :doc="doc" /><StatusBadge :status="doc.status" />
          <span v-if="corrections" class="badge-status" data-tone="annot"><AppIcon name="pencil" />Aprovado com {{ corrections }} {{ corrections === 1 ? 'campo conferido' : 'campos conferidos' }}</span>
          <span v-else-if="hasAccepted" class="badge-status" data-tone="warning"><AppIcon name="alert" />Aprovado com ressalvas</span>
          <span v-else-if="fields.length" class="badge-status" data-tone="success"><AppIcon name="check" />Validação aprovada</span>
        </template>
      </PageHeader>
      <ExecutionStamp kind="done" :at="doc.finishedAt ?? doc.createdAt" />
    </header>

    <ResultSummary :result="result" />

    <AppBanner v-if="hasAccepted" tone="warning" icon="alert" title="Aceito por quem revisou, apesar destes problemas">
      <ul>
        <li v-for="(message, key) in accepted" :key="key">{{ fieldLabel(result.documentType, String(key)) }}: {{ message }}</li>
      </ul>
    </AppBanner>

    <div class="result-grid">
      <BaseSheet as="article" ruler="top" title="Dados extraídos" title-id="h-data" aria-labelledby="h-data">
        <template #aside>
          <p class="legend"><span><span class="sw" aria-hidden="true" />Extraído pela IA</span><span><span class="sw corr" aria-hidden="true" />Informado por humano ✎</span></p>
        </template>
        <p v-if="!fields.length" class="sheet-body ink-2">O documento não é um contrato, uma fatura nem uma proposta comercial. Nenhum campo foi extraído.</p>
        <ExtractedField
          v-for="f in fields" :key="f.key" :field="f" :value="result.fields[f.key]"
          :evidence="evidenceOf(f.key)" :human="result.humanFields.includes(f.key)"
        />
      </BaseSheet>
      <aside class="aside">
        <BaseSheet v-if="result.summary" title="Resumo">
          <p class="sheet-body">{{ result.summary }}</p>
        </BaseSheet>
        <ResultActions :doc="doc" :result="result" />
      </aside>
    </div>
  </section>
</template>
