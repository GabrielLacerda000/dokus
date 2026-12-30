import { ApiError } from '~/api/errors'
import { createUpload, type UploadState } from '~/logic/upload'
import contractUrl from '../../../samples/contrato_trap_datas_invertidas.txt?url'
import invoiceUrl from '../../../samples/fatura_servicos_ti.pdf?url'

// Real files from the repository's sample set.
const SAMPLES = {
  invoice: { url: invoiceUrl, name: 'fatura_servicos_ti.pdf', type: 'application/pdf' },
  contract: { url: contractUrl, name: 'contrato_trap_datas_invertidas.txt', type: 'text/plain' },
}

/** The dropzone's state, and what happens to the app around a submission. */
export function useUpload() {
  const state = ref<UploadState>('idle')
  const file = ref<{ name: string, size?: number } | null>(null)
  const error = ref({ title: '', text: '' })
  const { refresh } = useDocuments()
  const { toast } = useToasts()
  const { limits, budgetExhausted, load: reloadLimits } = useLimits()
  let left = false

  onBeforeUnmount(() => { left = true })

  const { handleFiles, setDragging, send } = createUpload({
    uploadDocument: api.uploadDocument,
    maxBytes: () => limits.value?.maxBytes,
    budgetExhausted: () => budgetExhausted.value,
    reloadLimits,
    state: { state, file, error },
    async accepted(doc) {
      toast({ tone: 'success', icon: 'check', title: 'Arquivo enviado', text: 'A execução começou. Você pode sair desta tela.' })
      // Navigating reads the list again (see the documents plugin); read here only without it.
      if (left) refresh()
      else await navigateTo(`/executions/${doc.executionId}`)
    },
    failed({ title }, name) {
      if (left) toast({ tone: 'danger', icon: 'alertCircle', title, text: name })
    },
  })

  function useSample(sample: keyof typeof SAMPLES) {
    const { url, name, type } = SAMPLES[sample]
    send(name, async () => {
      const response = await fetch(url)
      if (!response.ok) throw new ApiError('unavailable', 'sample_unavailable')
      return new File([await response.blob()], name, { type })
    })
  }

  return { state, file, error, handleFiles, setDragging, useSample }
}
