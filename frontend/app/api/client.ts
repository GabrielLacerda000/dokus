// The REST API, as the front end sees it. Plain TypeScript (no Nuxt imports), so it is testable.
import { ApiError, conflict, readError, reprocessError, unavailable, unconfirmedUpload, uploadError } from './errors'
import { stepsFor } from './pipeline'
import { createUploadKeys } from './uploadKeys'
import type { Limits } from '../logic/limits'
import type { DocumentRecord, DocumentType, Evidence, ExecutionResult, ExecutionStatus, ExtractedData, Issue, ReviewData } from '../../shared/types/documents'

export type Fetch = (url: string, init?: RequestInit) => Promise<Response>

/** What never changes about a Document. */
interface DocumentIdentity {
  id: string
  filename: string
  mime_type: string
  created_at: string
}

/** `GET /api/documents` item; also the answer to an upload. */
interface DocumentRead extends DocumentIdentity {
  document_type: DocumentType | null
  status: ExecutionStatus
  execution_id: string
}

/** `GET /api/executions/{id}` */
interface ExecutionRead {
  document_id: string
  status: ExecutionStatus
  document_type: DocumentType | null
  issues: Issue[]
  error: string | null
  rejection_reason: string | null
  completed_at: string | null
}

/** `GET /api/executions/{id}/result` */
interface ResultRead {
  document_type: DocumentType | null
  fields: ExtractedData | null
  evidence: Evidence[]
  issues: Issue[]
  summary: string | null
  human_provided_fields: string[]
}

/** `GET /api/executions/{id}/review` */
interface ReviewDataRead {
  document_type: DocumentType
  fields: ExtractedData
  evidence: Evidence[]
  issues: Issue[]
  pages: string[]
}

export type Decision =
  | { decision: 'approve', corrections?: Record<string, unknown> }
  | { decision: 'reject', reason: string }

/** `issues` is what the Corrections were refused for; the Execution stays in Review. */
export type ReviewOutcome = { issues: Issue[] } | { status: ExecutionStatus }

const PAGE_SIZE = 200

// A request with no answer must end, or the screens would wait for it forever.
const TIMEOUT_MS = 15_000
// Sending 10 MB and reading its text takes longer.
const UPLOAD_TIMEOUT_MS = 90_000

export function createDokusApi(fetch: Fetch, { timeoutMs = TIMEOUT_MS } = {}) {
  /** `failure` says what a refusal means: it differs between uploads and reads. */
  async function request<T>(path: string, failure: (status: number, detail: unknown) => ApiError, init?: RequestInit): Promise<T> {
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
    if (!response.ok) throw failure(response.status, (body as { detail?: unknown } | null)?.detail)
    if (body === null) throw unavailable()
    return body as T
  }

  // Following an Execution reads it again and again; its Document is read only once.
  const identities = new Map<string, DocumentIdentity>()

  const readDocument = (id: string) =>
    request<DocumentRead>(`/documents/${encodeURIComponent(id)}`, readError([404]))

  /** A failed read throws before anything is kept, so the next call tries again. */
  async function readIdentity(documentId: string): Promise<DocumentIdentity> {
    let identity = identities.get(documentId)
    if (!identity) {
      const { id, filename, mime_type, created_at } = await readDocument(documentId)
      identity = { id, filename, mime_type, created_at }
      identities.set(documentId, identity)
    }
    return identity
  }

  const readPage = (cursor: string | null) => {
    const after = cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''
    return request<{ items: DocumentRead[], next_cursor: string | null }>(`/documents?limit=${PAGE_SIZE}${after}`, unavailable)
  }

  const uploadKeys = createUploadKeys()

  const executionUrl = (id: string) => `/executions/${encodeURIComponent(id)}`

  /** Reading something an Execution only has in one status: 409 means it is in another. */
  const readDetail = <T>(path: string) =>
    request<T>(path, (status, detail) => status === 409 ? conflict(detail) : readError([404, 422])(status, detail))

  return {
    async getLimits(): Promise<Limits> {
      const read = await request<{ max_bytes: number, max_characters: number, budget_exhausted: boolean }>('/limits', unavailable)
      return { maxBytes: read.max_bytes, maxCharacters: read.max_characters, budgetExhausted: read.budget_exhausted }
    },

    async uploadDocument(file: File): Promise<DocumentRecord> {
      const key = await uploadKeys.keyFor(file)
      const form = new FormData()
      form.append('file', file, file.name)
      try {
        const read = await request<DocumentRead>('/documents', uploadError, {
          method: 'POST',
          headers: { 'Idempotency-Key': key },
          body: form,
          signal: AbortSignal.timeout(UPLOAD_TIMEOUT_MS),
        })
        uploadKeys.answered(key)
        return toRecord(read)
      }
      catch (error) {
        // `request` throws only ApiError. With no answer the file may have arrived: keep its key.
        const { kind } = error as ApiError
        if (kind === 'unavailable') throw unconfirmedUpload()
        // A passing refusal is no verdict on the file either.
        if (kind !== 'busy') uploadKeys.answered(key)
        throw error
      }
    },

    async listDocuments(): Promise<DocumentRecord[]> {
      const documents: DocumentRecord[] = []
      let cursor: string | null = null
      do {
        const page: Awaited<ReturnType<typeof readPage>> = await readPage(cursor)
        documents.push(...page.items.map(toRecord))
        cursor = page.next_cursor
      } while (cursor)
      return documents
    },

    /** The newest Documents only: one request, however large the archive. */
    async listRecentDocuments(): Promise<DocumentRecord[]> {
      return (await readPage(null)).items.map(toRecord)
    },

    async getDocument(id: string): Promise<DocumentRecord> {
      return toRecord(await readDocument(id))
    },

    /** One Execution with its Document; it need not be the Document's latest one. */
    async getExecution(id: string): Promise<DocumentRecord> {
      // 422 here means the id in the URL is not even a UUID.
      const execution = await request<ExecutionRead>(`/executions/${encodeURIComponent(id)}`, readError([404, 422]))
      const document = await readIdentity(execution.document_id)
      return {
        ...toRecord({ ...document, execution_id: id, status: execution.status, document_type: execution.document_type }),
        errors: Object.fromEntries(execution.issues.map(i => [i.field, i.reason])),
        finishedAt: execution.completed_at ? new Date(execution.completed_at) : undefined,
        error: execution.error ?? undefined,
        rejectionReason: execution.rejection_reason ?? undefined,
      }
    },

    async getResult(executionId: string): Promise<ExecutionResult> {
      const read = await readDetail<ResultRead>(`${executionUrl(executionId)}/result`)
      return {
        documentType: read.document_type ?? 'unknown',
        fields: read.fields ?? {},
        evidence: read.evidence,
        issues: read.issues,
        summary: read.summary,
        humanFields: read.human_provided_fields,
        raw: read,
      }
    },

    async getReview(executionId: string): Promise<ReviewData> {
      const read = await readDetail<ReviewDataRead>(`${executionUrl(executionId)}/review`)
      return { documentType: read.document_type, fields: read.fields, evidence: read.evidence, issues: read.issues, pages: read.pages }
    },

    async submitReview(executionId: string, decision: Decision): Promise<ReviewOutcome> {
      let refused: Issue[] | undefined
      try {
        const read = await request<ExecutionRead>(`${executionUrl(executionId)}/review`, (status, detail) => {
          refused = status === 422 ? (detail as { issues?: Issue[] } | undefined)?.issues : undefined
          if (status === 409) return conflict(detail)
          if (status === 422 && !refused) return new ApiError('rejected', 'request_refused')
          return readError([404])(status, detail)
        }, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(decision),
          signal: AbortSignal.timeout(timeoutMs),
        })
        return { status: read.status }
      }
      catch (error) {
        if (refused) return { issues: refused }
        throw error
      }
    },

    /** Starts a new Execution of the Document and returns its id. */
    async reprocess(documentId: string): Promise<string> {
      const read = await request<{ id: string }>(
        `/documents/${encodeURIComponent(documentId)}/executions`,
        reprocessError,
        { method: 'POST', signal: AbortSignal.timeout(timeoutMs) },
      )
      return read.id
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
    errors: {},
    steps: stepsFor(read.status),
  }
}
