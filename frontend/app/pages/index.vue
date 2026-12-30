<script setup lang="ts">
useHead({ title: 'Enviar documento — Dokus' })
const { documents, loaded, listError } = useDocuments()
const recent = computed(() => documents.value.slice(0, 3))
const { described: limits, load: loadLimits } = useLimits()
onMounted(loadLimits)
</script>

<template>
  <section class="page" aria-labelledby="h-upload">
    <PageHeader eyebrow="Nova análise" title="Enviar documento" title-id="h-upload">
      <p class="t-body-lg ink-2" style="max-width: 62ch">O Dokus classifica o arquivo, extrai os dados e valida cada campo. Se a validação falhar mesmo depois de uma nova tentativa, o fluxo pausa e pede a sua revisão.</p>
    </PageHeader>
    <div class="upload-grid">
      <UploadDropzone />
      <BaseSheet as="aside" ruler="top" class="spec" aria-label="Requisitos do arquivo">
        <div class="spec-sec">
          <p class="t-label">Ficha de requisitos</p>
          <dl>
            <div><dt>Formatos</dt><dd>PDF ou TXT</dd></div>
            <div v-if="limits.size"><dt>Limite</dt><dd><span class="mono">{{ limits.size }}</span> por arquivo e {{ limits.text }}</dd></div>
            <div><dt>PDF</dt><dd>Precisa ter texto selecionável. Digitalizações sem OCR não são lidas.</dd></div>
            <div><dt>Reconhece</dt><dd>Contrato, fatura e proposta comercial</dd></div>
          </dl>
        </div>
        <div class="spec-sec">
          <p class="t-label">Enviados recentemente</p>
          <p v-if="listError" class="ink-2 t-caption" role="alert">{{ listError.title }}. A lista não pôde ser atualizada.</p>
          <p v-else-if="!loaded" class="muted t-caption">Carregando…</p>
          <p v-else-if="!recent.length" class="muted t-caption">Nenhum documento ainda.</p>
          <div class="recent">
            <button v-for="d in recent" :key="d.id" type="button" @click="navigateTo(executionPath(d))">
              <span class="r-name od-truncate">{{ d.filename }}</span>
              <span><StatusBadge :status="d.status" /></span>
            </button>
          </div>
        </div>
      </BaseSheet>
    </div>
  </section>
</template>
