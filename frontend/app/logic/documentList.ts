// The Document list: how it is read, kept current and what it announces. No Nuxt imports.
import type { ApiError } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'
import type { Clock } from './clock'
import { asApiError, isInProgress, pollDelay, type Cell } from './common'

/** A toast about an Execution that stopped running. */
export interface Notice {
  tone: 'success' | 'warning' | 'danger'
  icon: 'user' | 'check' | 'alertCircle'
  title: string
  text: string
  action: { label: string, run: () => void }
}

export interface DocumentListDeps {
  listDocuments: () => Promise<DocumentRecord[]>
  state: {
    documents: Cell<DocumentRecord[]>
    loaded: Cell<boolean>
    /** Set while the last attempt to read the list failed. */
    listError: Cell<ApiError | null>
  }
  notify: (notice: Notice) => void
  /** Takes the person to the Execution a notice is about. */
  open: (doc: DocumentRecord) => void
  clock: Clock
}

const NOTICES: Partial<Record<DocumentRecord['status'], Pick<Notice, 'tone' | 'icon' | 'title'> & { label: string }>> = {
  awaiting_review: { tone: 'warning', icon: 'user', title: 'Fluxo pausado para revisão', label: 'Revisar' },
  completed: { tone: 'success', icon: 'check', title: 'Documento concluído', label: 'Ver resultado' },
  failed: { tone: 'danger', icon: 'alertCircle', title: 'A execução falhou', label: 'Ver detalhes' },
}

export function createDocumentList({ listDocuments, state, notify, open, clock }: DocumentListDeps) {
  let inFlight: Promise<void> | null = null
  let stale = false
  let failures = 0
  let polling = false
  let timer: unknown

  function announce(next: DocumentRecord[]) {
    const running = new Set(state.documents.value.filter(isInProgress).map(d => d.executionId))
    for (const doc of next) {
      const notice = NOTICES[doc.status]
      if (!notice || !running.has(doc.executionId)) continue
      const { label, ...toast } = notice
      notify({ ...toast, text: doc.filename, action: { label, run: () => open(doc) } })
    }
  }

  /** Reads the whole list again. A call made during a read gets one more read after it. */
  function refresh(): Promise<void> {
    if (inFlight) {
      stale = true
      return inFlight
    }
    // The next poll is counted from the end of this read, whoever asked for it.
    clock.clearTimeout(timer)
    inFlight = (async () => {
      do {
        stale = false
        try {
          const next = await listDocuments()
          announce(next)
          state.documents.value = next
          state.loaded.value = true
          state.listError.value = null
          failures = 0
        }
        catch (error) {
          state.listError.value = asApiError(error)
          failures++
        }
      } while (stale)
    })().finally(() => {
      inFlight = null
      schedule()
    })
    return inFlight
  }

  /** A single timer, so a manual retry never starts a second polling loop. */
  function schedule() {
    if (!polling) return
    clock.clearTimeout(timer)
    timer = clock.setTimeout(tick, pollDelay(failures))
  }

  function tick() {
    if (state.listError.value || state.documents.value.some(isInProgress)) refresh()
    else schedule()
  }

  /** Reads now, then again while something can still change. */
  function poll() {
    polling = true
    refresh()
  }

  return { refresh, poll }
}
