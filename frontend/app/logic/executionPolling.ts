// Follows one Execution while it can still change. No Nuxt imports.
import type { ApiError } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'
import { STATUSES } from '../utils/documents'
import type { Clock } from './clock'
import { asApiError, isInProgress, type Cell } from './common'
import { createPoller } from './poller'
import type { Visibility } from './visibility'

export interface ExecutionPollingDeps {
  id: string
  getExecution: (id: string) => Promise<DocumentRecord>
  state: {
    /** The last answer read; it may be cached from an earlier visit. */
    doc: Cell<DocumentRecord | undefined>
    error: Cell<ApiError | null>
    lastPolledAt: Cell<Date | undefined>
  }
  announce: (text: string) => void
  clock: Clock
  visibility: Visibility
}

export function createExecutionPolling({ id, getExecution, state, announce, clock, visibility }: ExecutionPollingDeps) {
  const poller = createPoller({ tick: load, clock, visibility })
  let stopped = false

  /** One read at a time, so a manual retry never starts a second polling loop. */
  function load(): Promise<void> {
    return poller.run(read)
  }

  async function read() {
    try {
      const next = await getExecution(id)
      if (stopped) return
      const before = state.doc.value?.status
      state.doc.value = next
      state.error.value = null
      poller.succeeded()
      state.lastPolledAt.value = clock.now()
      if (before && before !== next.status) announce(`Execução: ${STATUSES[next.status].label.toLowerCase()}`)
    }
    catch (error) {
      if (stopped) return
      state.error.value = asApiError(error)
      poller.failed()
      if (state.error.value.kind === 'not_found') return poller.follow(false)
    }
    // An unreachable API is retried too, so the screen recovers by itself.
    const doc = state.doc.value
    poller.follow(!!(state.error.value || (doc && isInProgress(doc))))
  }

  function stop() {
    stopped = true
    poller.stop()
  }

  return { load, stop }
}
