<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

const props = defineProps<{ doc: DocumentRecord }>()
const flagged = computed(() => new Set(Object.keys(props.doc.errors).map(field => field.split('.')[0])).size)
</script>

<template>
  <div>
    <AppBanner v-if="isInProgress(doc)" tone="progress" icon="clock" :title="STATUSES[doc.status].label">
      <p class="banner-text">Esta tela se atualiza sozinha. Você pode sair dela; o documento continua sendo processado.</p>
    </AppBanner>
    <template v-else-if="doc.status === 'awaiting_review'">
      <AppBanner tone="warning" icon="user" title="Fluxo pausado: precisa de revisão">
        <p class="banner-text">A validação falhou na extração e na nova tentativa. Confira {{ flagged }} {{ flagged === 1 ? 'campo' : 'campos' }} com o original e decida.</p>
      </AppBanner>
      <div class="aside-actions mt-4"><BaseButton :to="executionPath(doc)" icon="split" block>Revisar agora</BaseButton></div>
    </template>
    <div v-else-if="doc.status === 'completed'" class="aside-actions">
      <BaseButton :to="executionPath(doc)" icon="fileText" block>Ver resultado</BaseButton>
    </div>
    <template v-else-if="doc.status === 'failed'">
      <AppBanner tone="danger" icon="alertCircle" title="A execução falhou">
        <p class="banner-text">O processamento parou antes de terminar.</p>
      </AppBanner>
      <div class="aside-actions mt-4"><BaseButton :to="executionPath(doc)" variant="secondary" block>Ver detalhes da falha</BaseButton></div>
    </template>
    <div v-else class="aside-actions"><BaseButton :to="executionPath(doc)" variant="secondary" block>Ver registro da rejeição</BaseButton></div>
  </div>
</template>
