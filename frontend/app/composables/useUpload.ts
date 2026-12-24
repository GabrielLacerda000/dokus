import type { Sample } from '~/mocks/engine'

const MAX_BYTES = 10 * 1024 * 1024

interface PendingFile { name: string, size: number, extension: string }

/** File checks and upload progress behind the dropzone. */
export function useUpload() {
  const state = ref<'idle' | 'dragging' | 'uploading' | 'error'>('idle')
  const file = ref<PendingFile | null>(null)
  const progress = ref(0)
  const error = ref({ title: '', text: '' })
  const { upload } = useDocuments()
  const { toast } = useToasts()
  let timer: ReturnType<typeof setInterval> | undefined

  onBeforeUnmount(() => clearInterval(timer))

  const percent = computed(() => Math.min(100, Math.round(progress.value)))

  function fail(title: string, text: string) {
    error.value = { title, text }
    state.value = 'error'
  }

  function start(next: PendingFile, sample?: Sample) {
    clearInterval(timer)
    file.value = next
    progress.value = 0
    state.value = 'uploading'
    timer = setInterval(() => {
      progress.value += 9 + Math.random() * 14
      if (progress.value < 100) return
      clearInterval(timer)
      state.value = 'idle'
      const doc = upload(next, sample)
      toast({ tone: 'success', icon: 'check', title: 'Arquivo enviado', text: 'A execução começou. Você pode sair desta tela.' })
      navigateTo(`/executions/${doc.executionId}`)
    }, 170)
  }

  function handleFiles(list?: FileList | null) {
    if (state.value === 'uploading' || !list?.length) return
    if (list.length > 1) return fail('Envie um arquivo por vez', `Você selecionou ${list.length} arquivos. O Dokus analisa um documento por execução.`)
    const f = list[0]!
    const extension = (f.name.split('.').pop() ?? '').toLowerCase()
    if (extension !== 'pdf' && extension !== 'txt') return fail('Formato não aceito', `“${f.name}” não é PDF nem TXT. Exporte o documento como PDF com texto selecionável ou como TXT.`)
    if (f.size > MAX_BYTES) return fail('Arquivo acima do limite', `“${f.name}” tem ${formatSize(f.size)}. O limite é 10 MB; divida o documento ou reduza as imagens.`)
    if (f.size === 0) return fail('Arquivo vazio', `“${f.name}” não tem conteúdo. Confira se o arquivo foi salvo corretamente.`)
    start({ name: f.name, size: f.size, extension })
  }

  function setDragging(dragging: boolean) {
    if (state.value === 'uploading') return
    if (dragging) state.value = 'dragging'
    else if (state.value === 'dragging') state.value = 'idle'
  }

  function cancel() {
    clearInterval(timer)
    state.value = 'idle'
    toast({ tone: 'neutral', icon: 'x', title: 'Envio cancelado' })
  }

  function useSample(sample: Sample) {
    if (sample === 'contract') start({ name: 'exemplo-contrato-consultoria-divergente.pdf', size: 612352, extension: 'pdf' }, sample)
    else start({ name: 'exemplo-fatura-nf-004571.pdf', size: 184320, extension: 'pdf' }, sample)
  }

  return { state, file, percent, error, handleFiles, setDragging, cancel, useSample }
}
