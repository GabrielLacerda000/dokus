<script setup lang="ts">
import { POLL_MS } from '~/mocks/engine'

const doc = useExecution()
useHead({ title: () => `Execução · ${doc.value?.filename ?? ''} — Dokus` })
const pollSeconds = String(POLL_MS / 1000).replace('.', ',')
</script>

<template>
  <ExecutionNotFound v-if="!doc" />
  <section v-else class="page" aria-labelledby="h-run">
    <BackCrumb />
    <PageHeader eyebrow="Execução" :code="doc.executionId" :title="doc.filename" title-id="h-run" variant="doc">
      <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
    </PageHeader>
    <div class="run-grid">
      <BaseSheet title="Pipeline" ruler="top">
        <template #aside>
          <p class="poll" :class="{ 'is-off': doc.status !== 'running' }">
            <span class="pulse" aria-hidden="true" />
            <span v-if="doc.status === 'running'">Consultando a cada {{ pollSeconds }} s · última às {{ formatTime(doc.lastPolledAt ?? new Date()) }}</span>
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
