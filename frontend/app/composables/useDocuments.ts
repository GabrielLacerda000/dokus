// The only door between the UI and its data.
import type { DocumentRecord, ExtractedData } from '~~/shared/types/documents'
import { createDokusApi } from '~/api/client'
import type { ApiError } from '~/api/errors'
import { systemClock } from '~/logic/clock'
import { systemVisibility } from '~/logic/visibility'
import { createDocumentList } from '~/logic/documentList'

export const api = createDokusApi((url, init) => fetch(url, init))

export { isInProgress } from '~/logic/common'

// Outside the composable: every caller shares the request in flight.
let list: ReturnType<typeof createDocumentList> | undefined

export function useDocuments() {
  const documents = useState<DocumentRecord[]>('documents', () => [])
  const loaded = useState('documents-loaded', () => false)
  /** Set while the last attempt to read the list failed. */
  const listError = useState<ApiError | null>('documents-error', () => null)
  const { toast } = useToasts()
  const router = useRouter()

  const awaitingReview = computed(() => documents.value.filter(d => d.status === 'awaiting_review').length)

  list ??= createDocumentList({
    listDocuments: api.listDocuments,
    listRecentDocuments: api.listRecentDocuments,
    getDocument: api.getDocument,
    state: { documents, loaded, listError },
    notify: toast,
    open: (doc) => { router.push(executionPath(doc)) },
    clock: systemClock,
    visibility: systemVisibility,
  })
  const { refresh, poll } = list

  // TODO(#28): POST /api/executions/{id}/review
  function approve(_doc: DocumentRecord, _values: ExtractedData): { errors: Record<string, string>, changed: number } {
    throw new Error('review is not wired to the API yet (#28)')
  }

  function reject(_doc: DocumentRecord, _reason: string): void {
    throw new Error('review is not wired to the API yet (#28)')
  }

  return { documents, loaded, listError, awaitingReview, refresh, poll, approve, reject }
}
