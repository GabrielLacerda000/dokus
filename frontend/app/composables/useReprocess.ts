import { asApiError } from '~/logic/common'

/** Starts a new Execution of a Document and takes the person to it. */
export function useReprocess() {
  const { toast } = useToasts()
  const { refresh } = useDocuments()
  const busy = ref(false)

  async function reprocess(documentId: string) {
    if (busy.value) return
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
    }
    finally {
      busy.value = false
    }
  }

  return { busy, reprocess }
}
