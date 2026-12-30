<script setup lang="ts">
import type { DocumentRecord, ExecutionResult } from '~~/shared/types/documents'
import { messageFor } from '~/api/messages'

const props = defineProps<{ doc: DocumentRecord, result: ExecutionResult }>()
const { toast } = useToasts()
const { busy, budgetExhausted, reprocess } = useReprocess()
const { load: loadLimits } = useLimits()
onMounted(loadLimits)

async function copyJson() {
  try {
    await navigator.clipboard.writeText(JSON.stringify(props.result.raw, null, 2))
    toast({ tone: 'success', icon: 'copy', title: 'JSON copiado', text: `Resultado de ${props.doc.filename}` })
  }
  catch {
    toast({ tone: 'danger', icon: 'alertCircle', ...messageFor('clipboard_blocked') })
  }
}
</script>

<template>
  <div class="aside-actions">
    <BaseButton icon="copy" @click="copyJson">Copiar dados em JSON</BaseButton>
    <BaseButton variant="secondary" icon="refresh" :loading="busy" :disabled="busy || budgetExhausted" @click="reprocess(doc.id)">Reprocessar documento</BaseButton>
    <BaseButton :to="`/executions/${doc.executionId}`" variant="ghost" icon="clock">Ver execução</BaseButton>
    <BudgetNotice />
  </div>
</template>
