// The only door between the UI and its data. Swap the mock calls for the REST API here.
import type { DocumentRecord, ExtractedData } from '~~/shared/types/documents'
import { advance, createDocument, resumeSeeded, setStep, type Sample } from '~/mocks/engine'
import { seedDocuments } from '~/mocks/seed'
import { validate } from '~/mocks/validate'

export function useDocuments() {
  const documents = useState<DocumentRecord[]>('documents', () => {
    const docs = seedDocuments()
    docs.filter(d => d.status === 'running').forEach(resumeSeeded)
    return docs
  })
  const { toast } = useToasts()
  const { announce } = useLiveMessage()
  const router = useRouter()

  const newestFirst = computed(() => [...documents.value].sort((a, b) => +b.createdAt - +a.createdAt))
  const awaitingReview = computed(() => documents.value.filter(d => d.status === 'awaiting_review').length)
  const byExecution = (id: string) => documents.value.find(d => d.executionId === id)

  function upload(file: { name: string, size: number, extension: string }, sample?: Sample) {
    documents.value.unshift(createDocument(file, sample))
    return documents.value[0]!
  }

  function poll() {
    for (const doc of documents.value) {
      if (doc.status !== 'running') continue
      const before = doc.steps.map(s => s.state).join()
      const event = advance(doc)
      const current = doc.steps.find(s => s.state === 'active' || s.state === 'waiting' || s.state === 'failed')
      if (current && before !== doc.steps.map(s => s.state).join() && router.currentRoute.value.params.id === doc.executionId) {
        announce(`${STEP_LABELS[current.key]}: ${stepStateLabel(current).toLowerCase()}`)
      }
      if (!event) continue
      const open = () => { router.push(executionPath(doc)) }
      if (event === 'awaiting_review') toast({ tone: 'warning', icon: 'user', title: 'Fluxo pausado para revisão', text: doc.filename, action: { label: 'Revisar', run: open } })
      if (event === 'completed') toast({ tone: 'success', icon: 'check', title: 'Documento concluído', text: doc.filename, action: { label: 'Ver resultado', run: open } })
      if (event === 'failed') toast({ tone: 'danger', icon: 'alertCircle', title: 'A execução falhou', text: doc.filename, action: { label: 'Ver detalhes', run: open } })
    }
  }

  /** Mirrors POST /api/executions/{id}/review: invalid corrections do not resume the run. */
  function approve(doc: DocumentRecord, values: ExtractedData) {
    const { errors } = validate(doc.documentType, values)
    if (Object.keys(errors).length) return { errors, changed: 0 }
    const now = new Date()
    const changed = Object.keys(values).filter(k => typeof values[k] === 'string' && values[k] !== doc.data[k])
    for (const k of changed) doc.corrections[k] = { was: String(doc.data[k]), by: 'Você', at: now }
    doc.data = values
    doc.errors = {}
    setStep(doc, 'review', 'done', `Aprovada com ${changed.length} ${changed.length === 1 ? 'correção' : 'correções'} por você.`)
    setStep(doc, 'finalize', 'done', 'Resultado gravado')
    doc.status = 'completed'
    doc.finishedAt = now
    return { errors, changed: changed.length }
  }

  function reject(doc: DocumentRecord, reason: string) {
    const now = new Date()
    doc.rejection = { reason, by: 'Você', at: now }
    setStep(doc, 'review', 'done', 'Decisão: rejeitar, por você.')
    setStep(doc, 'finalize', 'skipped', 'Não executada')
    doc.status = 'rejected'
    doc.finishedAt = now
  }

  return { documents, newestFirst, awaitingReview, byExecution, upload, poll, approve, reject }
}
