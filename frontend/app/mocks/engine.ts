// Fake pipeline: every poll advances each running execution by one job.
import type { DocumentRecord, DocumentType, Step, StepKey, StepState } from '~~/shared/types/documents'
import { SAMPLE_DATA, SOURCE_LINES, step } from './seed'
import { validate } from './validate'

export const POLL_MS = 1500

export type EngineEvent = 'awaiting_review' | 'completed' | 'failed'
type Job = (doc: DocumentRecord) => EngineEvent | void

const queues = new Map<string, Job[]>()

export function setStep(doc: DocumentRecord, key: StepKey, state: StepState, note?: string) {
  const s = doc.steps.find(x => x.key === key)
  if (!s) return
  const now = new Date()
  if (state === 'active') { s.startedAt = now; s.at = now }
  if (state === 'done' || state === 'failed' || state === 'waiting') s.at = now
  if ((state === 'done' || state === 'failed') && s.startedAt) s.durationMs = +now - +s.startedAt
  s.state = state
  s.note = note ?? null
}

function complete(doc: DocumentRecord): EngineEvent {
  doc.status = 'completed'
  doc.finishedAt = new Date()
  return 'completed'
}

const classify: Job[] = [
  (d) => { setStep(d, 'classify', 'active') },
  (d) => {
    d.classified = true
    setStep(d, 'classify', 'done', `${TYPES[d.documentType].label} · confiança ${formatPercent(d.confidence)}`)
    setStep(d, d.documentType === 'unknown' ? 'finalize' : 'extract', 'active')
  },
]

const extract: Job = (d) => {
  setStep(d, 'extract', 'done', `${SCHEMAS[d.documentType].length} campos extraídos`)
  setStep(d, 'validate', 'active')
}

const happyPath: Job[] = [
  extract,
  (d) => {
    setStep(d, 'validate', 'done', `${validate(d.documentType, d.data).rules.length} regras aprovadas`)
    setStep(d, 'review', 'skipped', 'Não necessária')
    setStep(d, 'finalize', 'active')
  },
  (d) => {
    setStep(d, 'finalize', 'done', 'Resultado gravado')
    return complete(d)
  },
]

const reviewPath: Job[] = [
  extract,
  (d) => {
    d.errors = validate(d.documentType, d.data).errors
    const labels = Object.keys(d.errors).map(k => fieldLabel(d.documentType, k).toLowerCase())
    setStep(d, 'validate', 'failed', `${labels.length} regras falharam: ${labels.join(' e ')}.`)
    const at = d.steps.findIndex(s => s.key === 'validate')
    d.steps.splice(at + 1, 0, { key: 'retry', state: 'pending', isNew: true } satisfies Step)
    setStep(d, 'retry', 'active')
  },
  () => {}, // the retry takes more than one poll
  (d) => {
    setStep(d, 'retry', 'failed', `Nova extração retornou os mesmos ${Object.keys(d.errors).length} erros.`)
    setStep(d, 'review', 'waiting', `Fluxo pausado desde ${formatTime(new Date())}.`)
    d.status = 'awaiting_review'
    return 'awaiting_review'
  },
]

// PRD 4.2: an unknown document skips extraction and completes with no fields.
const unknownPath: Job[] = [
  (d) => {
    for (const key of ['extract', 'validate', 'review'] as const) setStep(d, key, 'skipped', 'Não executada')
    setStep(d, 'finalize', 'done', 'Resultado gravado sem campos extraídos')
    return complete(d)
  },
]

/** Resumes a seeded execution that is already in the middle of extraction. */
export function resumeSeeded(doc: DocumentRecord) {
  queues.set(doc.id, [...happyPath])
}

export function advance(doc: DocumentRecord) {
  doc.lastPolledAt = new Date()
  return queues.get(doc.id)?.shift()?.(doc)
}

const randomId = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 8).toUpperCase()}`

// The real backend classifies by content; the mock can only guess from the file name.
function guessType(filename: string): DocumentType {
  const n = filename.toLowerCase()
  if (/contrat/.test(n)) return 'contract'
  if (/propost/.test(n)) return 'commercial_proposal'
  if (/fatura|nota|nf[-_ ]|boleto|invoice/.test(n)) return 'invoice'
  return 'unknown'
}

export type Sample = 'invoice' | 'contract'

export function createDocument(file: { name: string, size: number, extension: string }, sample?: Sample): DocumentRecord {
  const documentType = sample ?? guessType(file.name)
  const doc: DocumentRecord = {
    id: randomId('doc'),
    executionId: randomId('run'),
    filename: file.name,
    size: file.size,
    extension: file.extension,
    createdAt: new Date(),
    lastPolledAt: new Date(),
    documentType,
    classified: false,
    confidence: documentType === 'unknown' ? 0.38 : 0.9 + Math.random() * 0.07,
    status: 'running',
    data: {},
    errors: {},
    corrections: {},
    steps: (['classify', 'extract', 'validate', 'review', 'finalize'] as const).map(k => step(k, 'pending')),
  }

  let path = happyPath
  if (sample === 'contract') {
    doc.data = SAMPLE_DATA.atlas()
    doc.sourceLines = SOURCE_LINES.atlas
    path = reviewPath
  }
  else if (documentType === 'contract') doc.data = SAMPLE_DATA.galpao()
  else if (documentType === 'commercial_proposal') doc.data = SAMPLE_DATA.orbita()
  else if (documentType === 'invoice') doc.data = SAMPLE_DATA.papelaria()
  else path = unknownPath

  queues.set(doc.id, [...classify, ...path])
  return doc
}
