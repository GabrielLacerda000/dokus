import type { DocumentRecord, DocumentType, ExecutionStatus, FieldDef, Step, StepKey, StepState } from '~~/shared/types/documents'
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

export const STEP_LABELS: Record<StepKey, string> = {
  classify: 'Classificar',
  extract: 'Extrair',
  validate: 'Validar',
  retry: 'Nova tentativa',
  review: 'Revisão humana',
  finalize: 'Finalizar',
}

export const STEP_ICONS: Record<StepState, IconName> = {
  pending: 'dot', active: 'loader', done: 'check', failed: 'x', waiting: 'user', skipped: 'minus',
}

const STEP_STATE_LABELS: Record<StepState, string> = {
  pending: 'Pendente', active: 'Em andamento', done: 'Concluída', failed: 'Falhou', waiting: 'Aguardando revisão', skipped: 'Não executada',
}

export const stepStateLabel = (s: Step) =>
  s.state === 'skipped' && s.note === 'Não necessária' ? 'Não necessária' : STEP_STATE_LABELS[s.state]

export const SCHEMAS: Record<DocumentType, FieldDef[]> = {
  invoice: [
    { key: 'supplier', label: 'Fornecedor', kind: 'text' },
    { key: 'supplier_tax_id', label: 'CNPJ do fornecedor', kind: 'cnpj' },
    { key: 'invoice_number', label: 'Número da nota', kind: 'text' },
    { key: 'issue_date', label: 'Emissão', kind: 'date' },
    { key: 'due_date', label: 'Vencimento', kind: 'date' },
    { key: 'total_amount', label: 'Valor total', kind: 'money' },
    { key: 'items', label: 'Itens', kind: 'items' },
  ],
  contract: [
    { key: 'client', label: 'Contratante', kind: 'text' },
    { key: 'client_tax_id', label: 'CNPJ da contratante', kind: 'cnpj' },
    { key: 'contractor', label: 'Contratada', kind: 'text' },
    { key: 'contractor_tax_id', label: 'CNPJ da contratada', kind: 'cnpj' },
    { key: 'start_date', label: 'Vigência — início', kind: 'date' },
    { key: 'end_date', label: 'Vigência — fim', kind: 'date' },
    { key: 'monthly_amount', label: 'Valor mensal', kind: 'money' },
    { key: 'clauses', label: 'Cláusulas-chave', kind: 'list' },
  ],
  commercial_proposal: [
    { key: 'customer', label: 'Cliente', kind: 'text' },
    { key: 'issue_date', label: 'Data da proposta', kind: 'date' },
    { key: 'scope', label: 'Escopo', kind: 'prose' },
    { key: 'price', label: 'Preço', kind: 'money' },
    { key: 'expiration_date', label: 'Validade', kind: 'date' },
    { key: 'payment_terms', label: 'Condições de pagamento', kind: 'text' },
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
