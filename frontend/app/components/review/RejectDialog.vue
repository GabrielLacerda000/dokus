<script setup lang="ts">
import { messageFor } from '~/api/messages'

defineProps<{ sending: boolean }>()
const emit = defineEmits<{ confirm: [reason: string] }>()

const dialog = useTemplateRef('dialog')
const textarea = useTemplateRef('textarea')
const reason = ref('')
const invalid = ref(false)
const tooShort = messageFor('reason_too_short').text

watch(reason, (v) => { if (v.trim().length >= 5) invalid.value = false })

function open() {
  reason.value = ''
  invalid.value = false
  dialog.value?.showModal()
  requestAnimationFrame(() => requestAnimationFrame(() => textarea.value?.focus()))
}
const close = () => dialog.value?.close()
defineExpose({ open, close })

function confirm() {
  if (reason.value.trim().length < 5) {
    invalid.value = true
    textarea.value?.focus()
    return
  }
  emit('confirm', reason.value.trim())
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
        <textarea id="reject-reason" ref="textarea" v-model="reason" class="f-textarea" maxlength="1000" aria-describedby="reject-help reject-err" :aria-invalid="invalid" />
        <p id="reject-help" class="f-help">Ex.: documento duplicado, versão desatualizada, ilegível.</p>
        <p v-if="invalid" id="reject-err" class="f-error"><AppIcon name="alertCircle" /><span>{{ tooShort }}</span></p>
      </div>
    </div>
    <div class="dlg-foot">
      <BaseButton variant="secondary" @click="dialog?.close()">Voltar à revisão</BaseButton>
      <BaseButton variant="danger" :loading="sending" :disabled="sending" @click="confirm">Rejeitar documento</BaseButton>
    </div>
  </dialog>
</template>
