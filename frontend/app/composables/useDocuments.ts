// The only door between the UI and its data.
import type { DocumentRecord, ExtractedData } from '~~/shared/types/documents'
import { createDokusApi } from '~/api/client'
import { ApiError, unavailable } from '~/api/errors'

export const api = createDokusApi((url, init) => fetch(url, init))

export const asApiError = (error: unknown) => error instanceof ApiError ? error : unavailable()

export const isInProgress = (d: DocumentRecord) => d.status === 'pending' || d.status === 'running'

// Outside the composable: every caller shares the request in flight.
let inFlight: Promise<void> | null = null
let stale = false

export function useDocuments() {
  const documents = useState<DocumentRecord[]>('documents', () => [])
  const loaded = useState('documents-loaded', () => false)
  /** Set while the last attempt to read the list failed. */
  const listError = useState<ApiError | null>('documents-error', () => null)
  const { toast } = useToasts()
  const router = useRouter()

  const awaitingReview = computed(() => documents.value.filter(d => d.status === 'awaiting_review').length)

  function notify(next: DocumentRecord[]) {
    const running = new Set(documents.value.filter(isInProgress).map(d => d.executionId))
    for (const doc of next) {
      if (!running.has(doc.executionId)) continue
      const open = () => { router.push(executionPath(doc)) }
      if (doc.status === 'awaiting_review') toast({ tone: 'warning', icon: 'user', title: 'Fluxo pausado para revisão', text: doc.filename, action: { label: 'Revisar', run: open } })
      if (doc.status === 'completed') toast({ tone: 'success', icon: 'check', title: 'Documento concluído', text: doc.filename, action: { label: 'Ver resultado', run: open } })
      if (doc.status === 'failed') toast({ tone: 'danger', icon: 'alertCircle', title: 'A execução falhou', text: doc.filename, action: { label: 'Ver detalhes', run: open } })
    }
  }

  /** Reads the whole list again. A call made during a read gets one more read after it. */
  function refresh(): Promise<void> {
    if (inFlight) {
      stale = true
      return inFlight
    }
    inFlight = (async () => {
      do {
        stale = false
        try {
          const next = await api.listDocuments()
          notify(next)
          documents.value = next
          loaded.value = true
          listError.value = null
        }
        catch (error) {
          listError.value = asApiError(error)
        }
      } while (stale)
    })().finally(() => { inFlight = null })
    return inFlight
  }

  // TODO(#28): POST /api/executions/{id}/review
  function approve(_doc: DocumentRecord, _values: ExtractedData): { errors: Record<string, string>, changed: number } {
    throw new Error('review is not wired to the API yet (#28)')
  }

  function reject(_doc: DocumentRecord, _reason: string): void {
    throw new Error('review is not wired to the API yet (#28)')
  }

  return { documents, loaded, listError, awaitingReview, refresh, approve, reject }
}
