<script setup lang="ts">
const { state, file, percent, error, handleFiles, setDragging, cancel, useSample } = useUpload()
const input = useTemplateRef('input')

function onPick(event: Event) {
  const el = event.target as HTMLInputElement
  handleFiles(el.files)
  el.value = ''
}

function onDragLeave(event: DragEvent) {
  const zone = event.currentTarget as HTMLElement
  if (!zone.contains(event.relatedTarget as Node | null)) setDragging(false)
}

function onDrop(event: DragEvent) {
  setDragging(false)
  handleFiles(event.dataTransfer?.files)
}

// A file dropped outside the zone must not make the browser navigate to it.
const swallow = (e: DragEvent) => e.preventDefault()
onMounted(() => {
  window.addEventListener('dragover', swallow)
  window.addEventListener('drop', swallow)
})
onBeforeUnmount(() => {
  window.removeEventListener('dragover', swallow)
  window.removeEventListener('drop', swallow)
})
</script>

<template>
  <div>
    <div class="dropzone" :data-state="state" :aria-busy="state === 'uploading'" @dragenter.prevent="setDragging(true)" @dragover.prevent="setDragging(true)" @dragleave="onDragLeave" @drop.prevent="onDrop">
      <input ref="input" type="file" class="sr-only" accept=".pdf,.txt,application/pdf,text/plain" tabindex="-1" aria-hidden="true" @change="onPick">

      <template v-if="state === 'uploading' && file">
        <p class="dz-title">Enviando…</p>
        <div class="dz-file">
          <AppIcon name="fileText" />
          <div class="dz-file-meta">
            <span class="od-truncate" style="font-weight: 500">{{ file.name }}</span>
            <span class="mono t-caption muted">{{ formatSize(file.size) }} · {{ percent }}%</span>
            <span class="progress" role="progressbar" aria-label="Progresso do envio" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="percent"><span :style="{ '--p': percent / 100 }" /></span>
          </div>
          <BaseButton variant="ghost" @click="cancel">Cancelar</BaseButton>
        </div>
        <p class="dz-hint">Não feche esta página até o envio terminar.</p>
      </template>

      <template v-else>
        <template v-if="state === 'error'">
          <AppBanner tone="danger" icon="alertCircle" :title="error.title" role="alert" style="width: min(560px, 100%); text-align: left">
            <p class="banner-text">{{ error.text }}</p>
          </AppBanner>
          <p class="dz-hint">Arraste outro arquivo para cá ou</p>
          <BaseButton icon="upload" @click="input?.click()">Escolher outro arquivo</BaseButton>
        </template>
        <template v-else>
          <span class="dz-glyph"><AppIcon :name="state === 'dragging' ? 'download' : 'upload'" /></span>
          <p class="dz-title">{{ state === 'dragging' ? 'Solte para enviar' : 'Arraste o documento para esta folha' }}</p>
          <p class="dz-hint">{{ state === 'dragging' ? 'Um arquivo por vez: PDF ou TXT, até 10 MB.' : 'ou escolha no seu computador' }}</p>
          <BaseButton v-if="state !== 'dragging'" icon="upload" @click="input?.click()">Escolher arquivo</BaseButton>
        </template>
        <div class="dz-specs" aria-hidden="true">
          <span class="dz-spec"><AppIcon name="fileText" />PDF com texto</span>
          <span class="dz-spec"><AppIcon name="file" />TXT</span>
          <span class="dz-spec"><AppIcon name="info" />até 10 MB</span>
        </div>
      </template>
    </div>

    <div class="samples">
      <span>Sem um arquivo à mão? Teste com um exemplo:</span>
      <BaseButton variant="secondary" icon="receipt" @click="useSample('invoice')">Fatura sem divergências</BaseButton>
      <BaseButton variant="secondary" icon="signature" @click="useSample('contract')">Contrato com divergências</BaseButton>
    </div>
  </div>
</template>
