<script setup lang="ts">
const { doc, error: loadError, reload } = useExecution()
watch(() => doc.value?.status, (status) => {
  if (status && status !== 'awaiting_review') navigateTo(executionPath(doc.value!), { replace: true })
}, { immediate: true })
useHead({ title: () => `Revisão humana · ${doc.value?.filename ?? ''} — Dokus` })

const { fields, editable, draft, errors, refused, sending, commit, submit, discard } = useReview(doc)
const errorCount = computed(() => Object.keys(errors.value).length)

const tab = ref<'original' | 'fields'>('fields')
const target = ref<number | null>(null)
const original = useTemplateRef('original')
const form = useTemplateRef('form')
const dialog = useTemplateRef('dialog')

// Falls back to the extracted values when the document has no stored text.
const lines = computed(() => doc.value?.sourceLines
  ?? editable.value.map(f => `${f.label}: [[${f.key}:${doc.value?.data[f.key] ?? ''}]]`))
const lineOf = computed(() => {
  const map: Record<string, number> = {}
  lines.value.forEach((l, i) => { for (const m of l.matchAll(/\[\[(\w+):/g)) map[m[1]!] = i + 1 })
  return map
})

const isNarrow = () => window.matchMedia('(max-width: 960px)').matches

async function gotoLine(line: number) {
  if (isNarrow()) tab.value = 'original'
  await nextTick()
  original.value?.scrollTo(line)
  target.value = line
  setTimeout(() => { target.value = null }, 2200)
}

async function approve() {
  if (await submit()) return
  if (isNarrow()) tab.value = 'fields'
  await nextTick()
  form.value?.focusRefusal()
}
</script>

<template>
  <ExecutionFallback v-if="!doc" :error="loadError" @retry="reload" />
  <ScreenPending v-else-if="!Object.keys(doc.data).length" :doc="doc" />
  <section v-else class="page" aria-labelledby="h-rev">
    <BackCrumb />
    <PageHeader eyebrow="Revisão humana · fluxo pausado" :title="doc.filename" title-id="h-rev" variant="doc">
      <template #badges><TypeBadge :doc="doc" /><StatusBadge :status="doc.status" /></template>
    </PageHeader>

    <ReviewTabs v-model="tab" :error-count="errorCount" />

    <div class="review-split" :data-tab="tab">
      <OriginalPane ref="original" :lines="lines" :extension="doc.extension" :target="target" />
      <ReviewForm
        ref="form" v-model:draft="draft" :doc="doc" :fields="fields" :errors="errors" :refused="refused" :line-of="lineOf" :sending="sending"
        @commit="commit" @goto-line="gotoLine" @approve="approve" @reject="dialog?.open()"
      />
    </div>

    <RejectDialog ref="dialog" @confirm="discard" />
  </section>
</template>
