<script setup lang="ts">
import type { DocumentType } from '~~/shared/types/documents'
import { messageFor } from '~/api/messages'

const props = defineProps<{ documentType: DocumentType, errors: Record<string, string>, refused: Record<string, string> }>()
const errorCount = computed(() => Object.keys(props.errors).length)
const alert = useTemplateRef('alert')
const invalid = messageFor('invalid_corrections')

defineExpose({ focusRefusal: () => (alert.value?.$el as HTMLElement | undefined)?.focus() })

function gotoField(key: string) {
  const input = document.getElementById(`f-${key}`)
  input?.scrollIntoView({ block: 'center' })
  input?.focus({ preventScroll: true })
}
</script>

<template>
  <div class="form-errors">
    <AppBanner v-if="Object.keys(refused).length" ref="alert" tone="danger" icon="alertCircle" :title="invalid.title" role="alert" tabindex="-1">
      <template #title><span class="code-chip">422</span></template>
      <p class="banner-text">{{ invalid.text }}</p>
      <ul>
        <li v-for="(message, key) in refused" :key="key"><a :href="`#f-${key}`" @click.prevent="gotoField(String(key))">{{ fieldLabel(documentType, String(key)) }}</a>: {{ message }}</li>
      </ul>
    </AppBanner>
    <AppBanner v-if="errorCount" tone="warning" icon="alert" :title="`${errorCount} ${errorCount === 1 ? 'campo não passou' : 'campos não passaram'} na validação`">
      <p class="banner-text">A IA tentou extrair duas vezes. Compare com o original e corrija:</p>
      <ul>
        <li v-for="(_, key) in errors" :key="key"><a :href="`#f-${key}`" @click.prevent="gotoField(String(key))">{{ fieldLabel(documentType, String(key)) }}</a></li>
      </ul>
    </AppBanner>
    <AppBanner v-else tone="progress" icon="check" title="Nenhum erro pendente">
      <p class="banner-text">Os campos marcados foram ajustados. Revise e aprove para finalizar.</p>
    </AppBanner>
  </div>
</template>
