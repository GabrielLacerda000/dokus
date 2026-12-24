<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

const props = defineProps<{ doc: DocumentRecord }>()
const emit = defineEmits<{ reprocessed: [] }>()
const { toast } = useToasts()
const reprocessing = ref(false)

async function copyJson() {
  const d = props.doc
  const json = JSON.stringify({
    id: d.id, execution_id: d.executionId, filename: d.filename, document_type: d.documentType,
    confidence: Number(d.confidence.toFixed(2)), status: d.status, data: d.data, corrections: d.corrections,
  }, null, 2)
  try {
    await navigator.clipboard.writeText(json)
    toast({ tone: 'success', icon: 'copy', title: 'JSON copiado', text: `${Object.keys(d.data).length} campos de ${d.filename}` })
  }
  catch {
    toast({ tone: 'danger', icon: 'alertCircle', title: 'Não foi possível copiar', text: 'O navegador bloqueou a área de transferência nesta visualização.' })
  }
}

function reprocess() {
  if (reprocessing.value) return
  reprocessing.value = true
  setTimeout(() => {
    reprocessing.value = false
    emit('reprocessed')
    const kept = Object.keys(props.doc.corrections).length
    toast({ tone: 'success', icon: 'refresh', title: 'Extração reprocessada', text: kept ? `${kept} ${kept === 1 ? 'campo corrigido manteve' : 'campos corrigidos mantiveram'} o valor revisado.` : 'Nenhum valor mudou.' })
  }, 1200)
}
</script>

<template>
  <div class="aside-actions">
    <BaseButton icon="copy" @click="copyJson">Copiar dados em JSON</BaseButton>
    <BaseButton v-if="SCHEMAS[doc.documentType].length" variant="secondary" icon="refresh" :loading="reprocessing" @click="reprocess">Reprocessar extração</BaseButton>
    <BaseButton :to="`/executions/${doc.executionId}`" variant="ghost" icon="clock">Ver execução</BaseButton>
  </div>
</template>
