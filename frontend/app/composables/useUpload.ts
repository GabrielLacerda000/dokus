import { ApiError } from '~/api/errors'
import contractUrl from '../../../samples/contrato_trap_datas_invertidas.txt?url'
import invoiceUrl from '../../../samples/fatura_servicos_ti.pdf?url'

const MAX_BYTES = 10 * 1024 * 1024

// Real files from the repository's sample set.
const SAMPLES = {
  invoice: { url: invoiceUrl, name: 'fatura_servicos_ti.pdf', type: 'application/pdf' },
  contract: { url: contractUrl, name: 'contrato_trap_datas_invertidas.txt', type: 'text/plain' },
}

/** File checks and the request behind the dropzone. */
export function useUpload() {
  const state = ref<'idle' | 'dragging' | 'uploading' | 'error'>('idle')
  const file = ref<{ name: string, size?: number } | null>(null)
  const error = ref({ title: '', text: '' })
  const { refresh } = useDocuments()
  const { toast } = useToasts()
  let left = false

  onBeforeUnmount(() => { left = true })

  function fail(title: string, text: string) {
    error.value = { title, text }
    state.value = 'error'
  }

  /** `read` produces the file to send; a sample has to be downloaded first. */
  async function start(name: string, read: () => Promise<File>) {
    file.value = { name }
    state.value = 'uploading'
    try {
      const picked = await read()
      file.value = { name, size: picked.size }
      const doc = await api.uploadDocument(picked)
      state.value = 'idle'
      toast({ tone: 'success', icon: 'check', title: 'Arquivo enviado', text: 'A execução começou. Você pode sair desta tela.' })
      refresh()
      if (!left) await navigateTo(`/executions/${doc.executionId}`)
    }
    catch (e) {
      const { title, text } = asApiError(e)
      fail(title, text)
      if (left) toast({ tone: 'danger', icon: 'alertCircle', title, text: name })
    }
  }

  function handleFiles(list?: FileList | null) {
    if (state.value === 'uploading' || !list?.length) return
    if (list.length > 1) return fail('Envie um arquivo por vez', `Você selecionou ${list.length} arquivos. O Dokus analisa um documento por execução.`)
    const f = list[0]!
    const extension = (f.name.split('.').pop() ?? '').toLowerCase()
    if (extension !== 'pdf' && extension !== 'txt') return fail('Formato não aceito', `“${f.name}” não é PDF nem TXT. Exporte o documento como PDF com texto selecionável ou como TXT.`)
    if (f.size > MAX_BYTES) return fail('Arquivo acima do limite', `“${f.name}” tem ${formatSize(f.size)}. O limite é 10 MB; divida o documento ou reduza as imagens.`)
    if (f.size === 0) return fail('Arquivo vazio', `“${f.name}” não tem conteúdo. Confira se o arquivo foi salvo corretamente.`)
    start(f.name, async () => f)
  }

  function setDragging(dragging: boolean) {
    if (state.value === 'uploading') return
    if (dragging) state.value = 'dragging'
    else if (state.value === 'dragging') state.value = 'idle'
  }

  function useSample(sample: keyof typeof SAMPLES) {
    if (state.value === 'uploading') return
    const { url, name, type } = SAMPLES[sample]
    start(name, async () => {
      const response = await fetch(url)
      if (!response.ok) throw new ApiError('unavailable', 'Exemplo indisponível', 'Não foi possível carregar o arquivo de exemplo. Recarregue a página e tente de novo.')
      return new File([await response.blob()], name, { type })
    })
  }

  return { state, file, error, handleFiles, setDragging, useSample }
}
