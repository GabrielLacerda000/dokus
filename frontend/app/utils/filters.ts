import type { DocumentRecord, DocumentType, ExecutionStatus } from '~~/shared/types/documents'

export type FilterKey = 'type' | 'status'

export const TYPE_FILTERS: [DocumentType | 'all', string][] = [['all', 'Todos'], ['invoice', 'Fatura'], ['contract', 'Contrato'], ['commercial_proposal', 'Proposta'], ['unknown', 'Desconhecido']]
export const STATUS_FILTERS: [ExecutionStatus | 'all', string][] = [['all', 'Todos'], ['running', 'Em andamento'], ['awaiting_review', 'Revisão'], ['completed', 'Concluído'], ['rejected', 'Rejeitado'], ['failed', 'Falhou']]

export const matchesFilter = (d: DocumentRecord, key: FilterKey, value: string) =>
  value === 'all' || (key === 'type'
    ? d.classified && d.documentType === value
    // A queued execution counts as in progress.
    : (d.status === 'pending' ? 'running' : d.status) === value)
