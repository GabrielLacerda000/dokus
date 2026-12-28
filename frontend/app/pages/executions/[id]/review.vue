<script setup lang="ts">
import { readOriginal } from '~/logic/original'

const execution = useExecution()
const { doc, error: loadError, reload } = execution
const { data, error: detailError, load } = useDetail(execution, ['awaiting_review'], api.getReview)
useHead({ title: () => `Revisão humana · ${doc.value?.filename ?? ''} — Dokus` })

const { fields, draft, errors, refused, sending, changed, approve, reject } = useReview(data, reload)
const errorCount = computed(() => Object.keys(errors.value).length)
const original = computed(() => readOriginal(data.value?.pages ?? [], data.value?.evidence ?? []))
const retry = () => doc.value ? load() : reload()

const tab = ref<'original' | 'fields'>('fields')
const target = ref<number | null>(null)
const pane = useTemplateRef('pane')
const form = useTemplateRef('form')
const dialog = useTemplateRef('dialog')

const isNarrow = () => window.matchMedia('(max-width: 960px)').matches

async function gotoLine(line: number) {
  if (isNarrow()) tab.value = 'original'
  await nextTick()
  pane.value?.scrollTo(line)
  target.value = line
  setTimeout(() => { target.value = null }, 2200)
}

async function onApprove() {
  if (await approve()) return
  if (isNarrow()) tab.value = 'fields'
  await nextTick()
  form.value?.focusRefusal()
}

async function onReject(reason: string) {
  await reject(reason)
  dialog.value?.close()
}
</script>

<template>
  <ExecutionFallback v-if="!doc || !data || !draft" :error="loadError ?? detailError" @retry="retry" />
  <section v-else class="page" aria-labelledby="h-rev">
    <BackCrumb />
    <PageHeader eyebrow="Revisão humana · fluxo pausado" :title="doc.filename" title-id="h-rev" variant="doc">
      <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
    </PageHeader>

    <ReviewTabs v-model="tab" :error-count="errorCount" />

    <div class="review-split" :data-tab="tab">
      <OriginalPane ref="pane" :lines="original.lines" :extension="doc.extension" :target="target" />
      <ReviewForm
        ref="form" v-model:draft="draft" :document-type="data.documentType" :fields="fields" :extracted="data.fields"
        :errors="errors" :refused="refused" :line-of="original.lineOf" :sending="sending" :changed="changed"
        @goto-line="gotoLine" @approve="onApprove" @reject="dialog?.open()"
      />
    </div>

    <RejectDialog ref="dialog" :sending="sending" @confirm="onReject" />
  </section>
</template>
