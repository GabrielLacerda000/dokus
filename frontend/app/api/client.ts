// The REST API, as the front end sees it. Plain TypeScript (no Nuxt imports), so it is testable.
import { ApiError, errorFor, unavailable } from './errors'
import { stepsFor } from './pipeline'
import type { DocumentRecord, DocumentType, ExecutionStatus } from '../../shared/types/documents'

export type Fetch = (url: string, init?: RequestInit) => Promise<Response>

/** `GET /api/documents` item; also the answer to an upload. */
interface DocumentRead {
  id: string
  filename: string
  mime_type: string
  document_type: DocumentType | null
  status: ExecutionStatus
  execution_id: string
  created_at: string
}

/** `GET /api/executions/{id}` */
interface ExecutionRead {
  document_id: string
  status: ExecutionStatus
  document_type: DocumentType | null
  issues: { field: string, reason: string }[]
  completed_at: string | null
}

const PAGE_SIZE = 200

// A request with no answer must end, or the screens would wait for it forever.
const TIMEOUT_MS = 15_000
// Sending 10 MB and reading its text takes longer.
const UPLOAD_TIMEOUT_MS = 90_000

export function createDokusApi(fetch: Fetch, { timeoutMs = TIMEOUT_MS } = {}) {
  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    let response: Response
    let body: unknown
    try {
      response = await fetch(`/api${path}`, { signal: AbortSignal.timeout(timeoutMs), ...init })
      // An error page from a proxy is not JSON; the status is what matters then.
      body = await response.json().catch(() => null)
    }
    catch {
      throw unavailable()
    }
    if (!response.ok) throw errorFor(response.status, (body as { detail?: unknown } | null)?.detail)
    if (body === null) throw unavailable()
    return body as T
  }

  return {
    async uploadDocument(file: File): Promise<DocumentRecord> {
      const form = new FormData()
      form.append('file', file, file.name)
      return toRecord(await request<DocumentRead>('/documents', { method: 'POST', body: form, signal: AbortSignal.timeout(UPLOAD_TIMEOUT_MS) }))
    },

    async listDocuments(): Promise<DocumentRecord[]> {
      const documents: DocumentRecord[] = []
      let cursor: string | null = null
      do {
        const after: string = cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''
        const page: { items: DocumentRead[], next_cursor: string | null } = await request(`/documents?limit=${PAGE_SIZE}${after}`)
        documents.push(...page.items.map(toRecord))
        cursor = page.next_cursor
      } while (cursor)
      return documents
    },

    /** One Execution with its Document; it need not be the Document's latest one. */
    async getExecution(id: string): Promise<DocumentRecord> {
      let execution: ExecutionRead
      try {
        execution = await request(`/executions/${encodeURIComponent(id)}`)
      }
      catch (error) {
        // 422 here means the id in the URL is not even a UUID.
        if (error instanceof ApiError && error.kind === 'rejected') throw errorFor(404, null)
        throw error
      }
      const document = await request<DocumentRead>(`/documents/${execution.document_id}`)
      return {
        ...toRecord({ ...document, execution_id: id, status: execution.status, document_type: execution.document_type }),
        errors: Object.fromEntries(execution.issues.map(i => [i.field, i.reason])),
        finishedAt: execution.completed_at ? new Date(execution.completed_at) : undefined,
      }
    },
  }
}

function toRecord(read: DocumentRead): DocumentRecord {
  return {
    id: read.id,
    executionId: read.execution_id,
    filename: read.filename,
    extension: read.mime_type === 'application/pdf' ? 'pdf' : 'txt',
    createdAt: new Date(read.created_at),
    documentType: read.document_type ?? 'unknown',
    classified: read.document_type !== null,
    status: read.status,
    // Filled by the Result and Review screens' own requests (#27, #28).
    data: {},
    errors: {},
    corrections: {},
    steps: stepsFor(read.status),
  }
}
