import type { DocumentRecord } from '~~/shared/types/documents'
import { validate } from '~/mocks/validate'

/** Corrections, validation messages and the decision for one paused execution. */
export function useReview(doc: Ref<DocumentRecord | undefined>) {
  const { approve, reject } = useDocuments()
  const { toast } = useToasts()

  const fields = computed(() => doc.value ? SCHEMAS[doc.value.documentType] : [])
  const editable = computed(() => fields.value.filter(f => !isBlockField(f)))

  // Kept in shared state so typed corrections survive leaving the page.
  const draft = useState<Record<string, string>>(`draft-${useRoute().params.id}`, () =>
    Object.fromEntries(editable.value.map(f => [f.key, String(doc.value?.data[f.key] ?? '')])),
  )
  const errors = ref<Record<string, string>>({ ...doc.value?.errors })
  /** What the last approval attempt was refused for. */
  const refused = ref<Record<string, string>>({})
  const sending = ref(false)

  const values = () => ({ ...doc.value!.data, ...draft.value })

  /** Revalidates the field just left, plus the ones already showing an error. */
  function commit(key: string) {
    if (!doc.value) return
    const found = validate(doc.value.documentType, values()).errors
    const next: Record<string, string> = {}
    for (const f of editable.value) {
      if ((f.key === key || errors.value[f.key]) && found[f.key]) next[f.key] = found[f.key]!
    }
    errors.value = next
  }

  /** Resolves to `false` when the corrections are refused. */
  function submit() {
    return new Promise<boolean>((resolve) => {
      if (sending.value) return
      sending.value = true
      setTimeout(() => {
        sending.value = false
        const d = doc.value
        if (!d) return
        const result = approve(d, values())
        refused.value = result.errors
        if (Object.keys(result.errors).length) {
          errors.value = { ...result.errors }
          return resolve(false)
        }
        toast({ tone: 'success', icon: 'check', title: `Aprovado com ${result.changed} ${result.changed === 1 ? 'correção' : 'correções'}`, text: 'Os campos corrigidos ficam protegidos.' })
        navigateTo(executionPath(d))
        resolve(true)
      }, 900)
    })
  }

  function discard(reason: string) {
    const d = doc.value!
    reject(d, reason)
    toast({ tone: 'neutral', icon: 'ban', title: 'Documento rejeitado', text: 'A decisão e o motivo foram registrados.' })
    navigateTo(executionPath(d))
  }

  return { fields, editable, draft, errors, refused, sending, commit, submit, discard }
}
