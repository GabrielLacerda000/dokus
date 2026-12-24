<script setup lang="ts">
const emit = defineEmits<{ confirm: [reason: string] }>()

const dialog = useTemplateRef('dialog')
const textarea = useTemplateRef('textarea')
const reason = ref('')
const invalid = ref(false)
const sending = ref(false)

watch(reason, (v) => { if (v.trim().length >= 5) invalid.value = false })

function open() {
  reason.value = ''
  invalid.value = false
  dialog.value?.showModal()
  requestAnimationFrame(() => requestAnimationFrame(() => textarea.value?.focus()))
}
defineExpose({ open })

function confirm() {
  if (reason.value.trim().length < 5) {
    invalid.value = true
    textarea.value?.focus()
    return
  }
  sending.value = true
  setTimeout(() => {
    sending.value = false
    dialog.value?.close()
    emit('confirm', reason.value.trim())
  }, 700)
}
</script>

<template>
  <dialog ref="dialog" class="dlg" aria-labelledby="dlg-reject-title">
    <div class="dlg-head">
      <p class="t-label">Revisão humana</p>
      <h2 id="dlg-reject-title" class="t-section">Rejeitar este documento?</h2>
      <p class="ink-2 t-caption">Os dados extraídos não serão usados e a execução termina como <strong>rejeitada</strong>. Essa decisão fica registrada com o seu motivo.</p>
    </div>
    <div class="dlg-body">
      <div class="od-field" style="--od-gap: 6px">
        <label class="f-label" for="reject-reason"><span>Motivo da rejeição</span><span class="req">obrigatório</span></label>
        <textarea id="reject-reason" ref="textarea" v-model="reason" class="f-textarea" aria-describedby="reject-help reject-err" :aria-invalid="invalid" />
        <p id="reject-help" class="f-help">Ex.: documento duplicado, versão desatualizada, ilegível.</p>
        <p v-if="invalid" id="reject-err" class="f-error"><AppIcon name="alertCircle" /><span>Descreva o motivo em pelo menos 5 caracteres. Ele fica registrado no histórico do documento.</span></p>
      </div>
    </div>
    <div class="dlg-foot">
      <BaseButton variant="secondary" @click="dialog?.close()">Voltar à revisão</BaseButton>
      <BaseButton variant="danger" :loading="sending" :disabled="sending" @click="confirm">Rejeitar documento</BaseButton>
    </div>
  </dialog>
</template>
