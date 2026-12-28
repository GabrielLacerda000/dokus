<script setup lang="ts">
const { doc, error, lastPolledAt, freshStatus, reload } = useExecution()
// After a Review the person waits here, and is taken on once the Execution ends.
if (useRoute().query.follow) {
  watch(freshStatus, (status) => {
    if (status && !isInProgress(doc.value!) && status !== 'awaiting_review') navigateTo(executionPath(doc.value!), { replace: true })
  })
}
useHead({ title: () => `Execução · ${doc.value?.filename ?? ''} — Dokus` })
const pollSeconds = String(POLL_MS / 1000).replace('.', ',')
</script>

<template>
  <ExecutionFallback v-if="!doc" :error="error" @retry="reload" />
  <section v-else class="page" aria-labelledby="h-run">
    <BackCrumb />
    <PageHeader eyebrow="Execução" :code="shortId(doc.executionId)" :title="doc.filename" title-id="h-run" variant="doc">
      <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
    </PageHeader>
    <div class="run-grid">
      <BaseSheet title="Pipeline" ruler="top">
        <template #aside>
          <p class="poll" :class="{ 'is-off': !isInProgress(doc) || error }">
            <span class="pulse" aria-hidden="true" />
            <span v-if="error">{{ error.title }} · tentando de novo</span>
            <span v-else-if="isInProgress(doc)">Consultando a cada {{ pollSeconds }} s<template v-if="lastPolledAt"> · última às {{ formatTime(lastPolledAt) }}</template></span>
            <span v-else>Atualização automática encerrada</span>
          </p>
        </template>
        <div class="sheet-body"><PipelineStepper :steps="doc.steps" /></div>
      </BaseSheet>
      <aside class="aside">
        <ExecutionStatusPanel :doc="doc" />
        <ExecutionFacts :doc="doc" />
      </aside>
    </div>
  </section>
</template>
