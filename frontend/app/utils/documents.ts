import type { DocumentRecord, DocumentType, ExecutionStatus, FieldDef, StepKey, StepState } from '~~/shared/types/documents'
import type { IconName } from './icons'

export const TYPES: Record<DocumentType, { label: string, code: string }> = {
  invoice: { label: 'Fatura', code: 'FAT' },
  contract: { label: 'Contrato', code: 'CTR' },
  commercial_proposal: { label: 'Proposta', code: 'PRP' },
  unknown: { label: 'Desconhecido', code: '???' },
}

export const STATUSES: Record<ExecutionStatus, { label: string, tone: string, icon: IconName }> = {
  pending: { label: 'Na fila', tone: 'neutral', icon: 'clock' },
  running: { label: 'Em andamento', tone: 'progress', icon: 'loader' },
  awaiting_review: { label: 'Aguardando revisão', tone: 'warning', icon: 'user' },
  completed: { label: 'Concluído', tone: 'success', icon: 'check' },
  rejected: { label: 'Rejeitado', tone: 'neutral', icon: 'ban' },
  failed: { label: 'Falhou', tone: 'danger', icon: 'alertCircle' },
}

export const POLL_MS = 1500
export const MAX_POLL_MS = 30_000

export const STEP_LABELS: Record<StepKey, string> = {
  queue: 'Na fila',
  processing: 'Processamento automático',
  review: 'Revisão humana',
  finalize: 'Resultado',
}

export const STEP_ICONS: Record<StepState, IconName> = {
  pending: 'dot', active: 'loader', done: 'check', failed: 'x', waiting: 'user', skipped: 'minus',
}

export const STEP_STATE_LABELS: Record<StepState, string> = {
  pending: 'Pendente', active: 'Em andamento', done: 'Concluída', failed: 'Falhou', waiting: 'Aguardando revisão', skipped: 'Não executada',
}

/** Ids are UUIDs; the start is enough to tell rows apart. */
export const shortId = (id: string) => id.slice(0, 8)

// The fields of each category, with the names the API uses.
export const SCHEMAS: Record<DocumentType, FieldDef[]> = {
  invoice: [
    { key: 'issuer', label: 'Emitente', kind: 'text' },
    { key: 'recipient', label: 'Destinatário', kind: 'text' },
    { key: 'issuer_tax_id', label: 'CNPJ/CPF do emitente', kind: 'tax_id' },
    { key: 'issue_date', label: 'Emissão', kind: 'date' },
    { key: 'items', label: 'Itens', kind: 'items' },
    { key: 'discount', label: 'Desconto', kind: 'money' },
    { key: 'shipping', label: 'Frete', kind: 'money' },
    { key: 'additional_taxes', label: 'Impostos somados ao total', kind: 'money' },
    { key: 'total_amount', label: 'Valor total', kind: 'money' },
  ],
  contract: [
    { key: 'parties', label: 'Partes', kind: 'list' },
    { key: 'subject', label: 'Objeto', kind: 'prose' },
    { key: 'start_date', label: 'Vigência — início', kind: 'date' },
    { key: 'end_date', label: 'Vigência — fim', kind: 'date' },
    { key: 'duration', label: 'Duração', kind: 'text' },
    { key: 'total_amount', label: 'Valor total', kind: 'money' },
  ],
  commercial_proposal: [
    { key: 'company', label: 'Empresa', kind: 'text' },
    { key: 'document_date', label: 'Data da proposta', kind: 'date' },
    { key: 'expiration_date', label: 'Validade', kind: 'date' },
    { key: 'services', label: 'Serviços', kind: 'items' },
    { key: 'total_price', label: 'Preço total', kind: 'money' },
  ],
  unknown: [],
}

export const isBlockField = (f: FieldDef) => f.kind === 'items' || f.kind === 'list'

export const fieldLabel = (type: DocumentType, key: string) =>
  SCHEMAS[type].find(f => f.key === key)?.label ?? key

/** Page that matches the current state of an execution. */
export function executionPath(doc: DocumentRecord) {
  const suffix: Record<ExecutionStatus, string> = {
    pending: '', running: '', awaiting_review: '/review', completed: '/result', rejected: '/record', failed: '/record',
  }
  return `/executions/${doc.executionId}${suffix[doc.status]}`
}
