export type DocumentType = 'contract' | 'invoice' | 'commercial_proposal' | 'unknown'
export type ExecutionStatus = 'pending' | 'running' | 'awaiting_review' | 'completed' | 'rejected' | 'failed'
export type StepKey = 'queue' | 'processing' | 'review' | 'finalize'
export type StepState = 'pending' | 'active' | 'done' | 'failed' | 'waiting' | 'skipped'

export interface Step {
  key: StepKey
  state: StepState
}

export interface LineItem {
  description: string | null
  /** A decimal as the API writes it, e.g. "1500.00". */
  amount: string | null
}

/** One extracted value as the API writes it: dates in ISO form, amounts as decimal strings. */
export type FieldValue = string | string[] | LineItem[] | null
export type ExtractedData = Record<string, FieldValue>
export type FieldKind = 'text' | 'prose' | 'tax_id' | 'date' | 'money' | 'items' | 'list'

export interface FieldDef {
  key: string
  label: string
  kind: FieldKind
}

export interface Evidence {
  field: string
  quote: string
  page: number
}

export interface Issue {
  field: string
  reason: string
}

export interface ExecutionResult {
  documentType: DocumentType
  fields: ExtractedData
  evidence: Evidence[]
  issues: Issue[]
  summary: string | null
  humanFields: string[]
  /** The answer as the API sent it, for "copy as JSON". */
  raw: unknown
}

export interface ReviewData {
  documentType: DocumentType
  fields: ExtractedData
  evidence: Evidence[]
  issues: Issue[]
  /** Document text, one entry per page. */
  pages: string[]
}

export interface DocumentRecord {
  id: string
  executionId: string
  filename: string
  extension: string
  createdAt: Date
  finishedAt?: Date
  documentType: DocumentType
  classified: boolean
  status: ExecutionStatus
  /** Field → reason, for the Issues of the Execution. */
  errors: Record<string, string>
  steps: Step[]
  /** `type: message` of a failed Execution. */
  error?: string
  rejectionReason?: string
}
