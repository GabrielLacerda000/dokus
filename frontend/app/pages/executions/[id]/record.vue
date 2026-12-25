<script setup lang="ts">
const { doc, error, reload } = useExecution()
useHead({ title: () => `Registro final · ${doc.value?.filename ?? ''} — Dokus` })
</script>

<template>
  <ExecutionFallback v-if="!doc" :error="error" @retry="reload" />
  <ScreenPending v-else-if="!doc.rejection && !doc.failure" :doc="doc" />
  <section v-else class="page" aria-labelledby="h-fin">
    <BackCrumb />
    <BaseSheet as="article" ruler="top">
      <div class="final-card">
        <PageHeader as="div" eyebrow="Registro final" :code="doc.id" :title="doc.filename" title-id="h-fin" variant="doc">
          <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
          <p v-if="doc.rejection" class="ink-2 mt-2" style="max-width: 60ch">Uma pessoa revisou este documento e decidiu não aproveitar os dados extraídos. Nada foi gravado como resultado.</p>
        </PageHeader>
        <ExecutionStamp :kind="doc.rejection ? 'reject' : 'fail'" :at="doc.rejection?.at ?? doc.finishedAt ?? doc.createdAt" />
      </div>

      <template v-if="doc.rejection">
        <div class="sheet-body" style="padding-top: 0">
          <p class="t-label" style="margin-bottom: 8px">Motivo registrado</p>
          <blockquote class="quote">“{{ doc.rejection.reason }}”<p class="quote-by">{{ doc.rejection.by }} · {{ formatDateTime(doc.rejection.at) }}</p></blockquote>
        </div>
        <details class="muted-data" style="border-top: 1px solid var(--c-rule)">
          <summary><AppIcon name="chevronDown" /><span>Dados extraídos (não utilizados)</span></summary>
          <div><ExtractedField v-for="f in SCHEMAS[doc.documentType]" :key="f.key" :field="f" :doc="doc" show-errors /></div>
        </details>
      </template>

      <div v-else-if="doc.failure" class="sheet-body od-stack" style="--od-gap: 24px; padding-top: 0">
        <AppBanner tone="danger" icon="alertCircle" :title="`A execução parou na etapa ${doc.failure.step}`">
          <p class="banner-text">{{ doc.failure.message }}</p>
          <p class="banner-text">Código: <span class="code-chip">{{ doc.failure.code }}</span> · execução <span class="mono">{{ doc.executionId }}</span></p>
        </AppBanner>
        <div class="od-stack">
          <p class="t-label">O que fazer</p>
          <ul class="todo">
            <li>Aguarde alguns minutos: falhas do provedor de IA costumam ser temporárias.</li>
            <li>Envie de novo. Cada envio cria uma execução nova; esta fica registrada como falha.</li>
          </ul>
        </div>
      </div>
    </BaseSheet>
    <div class="badges">
      <BaseButton to="/" icon="upload">{{ doc.rejection ? 'Enviar novo documento' : 'Enviar outro arquivo' }}</BaseButton>
      <BaseButton :to="`/executions/${doc.executionId}`" variant="secondary" icon="clock">Ver execução</BaseButton>
    </div>
  </section>
</template>
