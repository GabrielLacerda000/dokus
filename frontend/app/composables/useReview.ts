import type { DocumentRecord, ReviewData } from '~~/shared/types/documents'
import type { Decision } from '~/api/client'
import type { Toast } from '~/composables/useToasts'
import { asApiError } from '~/logic/common'
import { explainIssues } from '~/logic/explain'
import { correctionsFrom, draftFrom, type Draft } from '~/logic/review'

/** Corrections, Issues and the Decision for one paused Execution. */
export function useReview(data: Ref<ReviewData | undefined>, reload: () => Promise<void>) {
  const id = String(useRoute().params.id)
  const { refresh } = useDocuments()
  const { toast } = useToasts()
  const executions = useState<Record<string, DocumentRecord | undefined>>('executions')

  const fields = computed(() => data.value ? SCHEMAS[data.value.documentType] : [])
  // Kept in shared state so typed corrections survive leaving the page.
  const draft = useState<Draft | null>(`draft-${id}`, () => null)
  watch(data, (next) => {
    if (next) draft.value ??= draftFrom(SCHEMAS[next.documentType], next.fields)
  }, { immediate: true })

  const errors = computed(() => explainIssues(data.value?.issues ?? []))
  /** What the last approval attempt was refused for. */
  const refused = ref<Record<string, string>>({})
  const sending = ref(false)

  const corrections = () => data.value && draft.value
    ? correctionsFrom(fields.value, data.value.fields, draft.value, data.value.issues)
    : undefined
  const changed = computed(() => corrections() !== undefined)

  /** Resolves to `false` when the Execution stays in Review. */
  async function decide(decision: Decision, done: Omit<Toast, 'id'>) {
    if (sending.value) return false
    sending.value = true
    try {
      const outcome = await api.submitReview(id, decision)
      if ('issues' in outcome) {
        refused.value = explainIssues(outcome.issues)
        return false
      }
      draft.value = null
      // The cached Execution still says awaiting_review.
      executions.value = { ...executions.value, [id]: undefined }
      refresh()
      toast(done)
      await navigateTo(`/executions/${id}?follow=1`)
      return true
    }
    catch (error) {
      const { kind, title, text } = asApiError(error)
      toast({ tone: 'danger', icon: 'alertCircle', title, text })
      if (kind === 'conflict') await reload()
      return false
    }
    finally {
      sending.value = false
    }
  }

  function approve() {
    refused.value = {}
    const values = corrections()
    const count = Object.keys(values ?? {}).length
    return decide(
      { decision: 'approve', corrections: values },
      { tone: 'success', icon: 'check', title: values ? `Aprovado com ${count} ${count === 1 ? 'campo conferido' : 'campos conferidos'}` : 'Aprovado sem alterações', text: 'O processamento foi retomado.' },
    )
  }

  const reject = (reason: string) => decide(
    { decision: 'reject', reason },
    { tone: 'neutral', icon: 'ban', title: 'Documento rejeitado', text: 'A decisão e o motivo foram registrados.' },
  )

  return { fields, draft, errors, refused, sending, changed, approve, reject }
}
