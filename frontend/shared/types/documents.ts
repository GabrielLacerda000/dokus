export type DocumentType = 'contract' | 'invoice' | 'commercial_proposal' | 'unknown'
export type ExecutionStatus = 'pending' | 'running' | 'awaiting_review' | 'completed' | 'rejected' | 'failed'
export type StepKey = 'classify' | 'extract' | 'validate' | 'retry' | 'review' | 'finalize'
export type StepState = 'pending' | 'active' | 'done' | 'failed' | 'waiting' | 'skipped'

export interface Step {
  key: StepKey
  state: StepState
  note?: string | null
  at?: Date
  startedAt?: Date
  durationMs?: number
  isNew?: boolean
}

export interface LineItem {
  description: string
  quantity: number
  unitPrice: number
}

export type FieldValue = string | string[] | LineItem[]
export type ExtractedData = Record<string, FieldValue>
export type FieldKind = 'text' | 'prose' | 'cnpj' | 'date' | 'money' | 'items' | 'list'

export interface FieldDef {
  key: string
  label: string
  kind: FieldKind
}

export interface Correction {
  was: string
  by: string
  at: Date
}

export interface DocumentRecord {
  id: string
  executionId: string
  filename: string
  size: number
  extension: string
  createdAt: Date
  finishedAt?: Date
  lastPolledAt?: Date
  documentType: DocumentType
  classified: boolean
  confidence: number
  status: ExecutionStatus
  data: ExtractedData
  errors: Record<string, string>
  corrections: Record<string, Correction>
  steps: Step[]
  /** Original text; `[[field:quote]]` marks where a field was found. */
  sourceLines?: string[]
  rejection?: { reason: string, by: string, at: Date }
  failure?: { step: string, code: string, message: string }
}
