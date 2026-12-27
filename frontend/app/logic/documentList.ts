// The Document list: how it is read, kept current and what it announces. No Nuxt imports.
import type { ApiError } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'
import type { Clock } from './clock'
import { asApiError, isInProgress, type Cell } from './common'
import { createPoller } from './poller'
import type { Visibility } from './visibility'

/** A toast about an Execution that stopped running. */
export interface Notice {
  tone: 'success' | 'warning' | 'danger'
  icon: 'user' | 'check' | 'alertCircle'
  title: string
  text: string
  action: { label: string, run: () => void }
}

export interface DocumentListDeps {
  /** The whole list. */
  listDocuments: () => Promise<DocumentRecord[]>
  /** Its first page, newest first. */
  listRecentDocuments: () => Promise<DocumentRecord[]>
  getDocument: (id: string) => Promise<DocumentRecord>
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
  visibility: Visibility
}

const NOTICES: Partial<Record<DocumentRecord['status'], Pick<Notice, 'tone' | 'icon' | 'title'> & { label: string }>> = {
  awaiting_review: { tone: 'warning', icon: 'user', title: 'Fluxo pausado para revisão', label: 'Revisar' },
  completed: { tone: 'success', icon: 'check', title: 'Documento concluído', label: 'Ver resultado' },
  failed: { tone: 'danger', icon: 'alertCircle', title: 'A execução falhou', label: 'Ver detalhes' },
}

export function createDocumentList({ listDocuments, listRecentDocuments, getDocument, state, notify, open, clock, visibility }: DocumentListDeps) {
  const poller = createPoller({ tick, clock, visibility })
  let stale = false
  /** Set while the last read of the whole list failed; only that is retried by reading it all. */
  let fullReadFailed = false
  /** The Documents on the first page when a poll last read it. */
  let firstPage: Set<string> | null = null
  let lastReadWasFirstPage = false
  let lastReadAlone: string | undefined

  function notifyStopped(next: DocumentRecord[]) {
    const running = new Set(state.documents.value.filter(isInProgress).map(d => d.executionId))
    for (const doc of next) {
      const notice = NOTICES[doc.status]
      if (!notice || !running.has(doc.executionId)) continue
      const { label, ...toast } = notice
      notify({ ...toast, text: doc.filename, action: { label, run: () => open(doc) } })
    }
  }

  /** The whole list, as the app opens, on navigation and when retrying that. */
  async function readAll() {
    try {
      const all = await listDocuments()
      fullReadFailed = false
      firstPage = null
      state.loaded.value = true
      return all
    }
    catch (error) {
      fullReadFailed = true
      throw error
    }
  }

  async function readFirstPage() {
    const page = await listRecentDocuments()
    firstPage = new Set(page.map(d => d.id))
    return [...page, ...state.documents.value.filter(d => !firstPage!.has(d.id))]
  }

  async function readAlone(id: string) {
    const doc = await getDocument(id)
    return state.documents.value.map(d => d.id === id ? doc : d)
  }

  /**
   * One request: the first page, taking turns with the Documents in progress that are
   * not on it, one at a time.
   */
  function readRecent() {
    const older = firstPage ? state.documents.value.filter(d => isInProgress(d) && !firstPage!.has(d.id)) : []
    if (!lastReadWasFirstPage || !older.length) {
      lastReadWasFirstPage = true
      return readFirstPage()
    }
    lastReadWasFirstPage = false
    const next = older[(older.findIndex(d => d.id === lastReadAlone) + 1) % older.length]!
    lastReadAlone = next.id
    return readAlone(next.id)
  }

  /** One read at a time. A refresh asked for during it follows it. */
  function run(first: () => Promise<DocumentRecord[]>): Promise<void> {
    return poller.run(async () => {
      let read = first
      do {
        stale = false
        try {
          const next = await read()
          notifyStopped(next)
          state.documents.value = next
          state.listError.value = null
          poller.succeeded()
        }
        catch (error) {
          state.listError.value = asApiError(error)
          poller.failed()
        }
        read = readAll
      } while (stale)
    })
  }

  /** Reads the whole list again. A call made during a read gets one more read after it. */
  function refresh(): Promise<void> {
    if (poller.busy()) stale = true
    return run(readAll)
  }

  function tick() {
    if (fullReadFailed) refresh()
    else if (state.listError.value || state.documents.value.some(isInProgress)) run(readRecent)
    else poller.schedule()
  }

  /** Reads now, then again while something can still change and the tab is visible. */
  function poll() {
    poller.follow(true)
    refresh()
  }

  return { refresh, poll }
}
