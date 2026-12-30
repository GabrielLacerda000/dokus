import { asApiError } from '~/logic/common'
import { rereadAfterRefusal } from '~/logic/limits'

/** Starts a new Execution of a Document and takes the person to it. */
export function useReprocess() {
  const { toast } = useToasts()
  const { refresh } = useDocuments()
  const busy = ref(false)
  const { budgetExhausted, load: reloadLimits } = useLimits()
  onMounted(reloadLimits)

  async function reprocess(documentId: string) {
    if (busy.value || budgetExhausted.value) return
    busy.value = true
    try {
      const executionId = await api.reprocess(documentId)
      refresh()
      toast({ tone: 'success', icon: 'refresh', title: 'Reprocessamento iniciado', text: 'Uma nova execução começou. Correções anteriores não são levadas para ela.' })
      await navigateTo(`/executions/${executionId}`)
    }
    catch (error) {
      const { title, text } = asApiError(error)
      toast({ tone: 'danger', icon: 'alertCircle', title, text })
      rereadAfterRefusal(error, reloadLimits)
    }
    finally {
      busy.value = false
    }
  }

  return { busy, budgetExhausted, reprocess }
}
