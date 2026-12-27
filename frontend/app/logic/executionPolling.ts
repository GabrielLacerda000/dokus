// Follows one Execution while it can still change. No Nuxt imports.
import type { ApiError } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'
import { STATUSES } from '../utils/documents'
import type { Clock } from './clock'
import { asApiError, isInProgress, pollDelay, type Cell } from './common'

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
}

export function createExecutionPolling({ id, getExecution, state, announce, clock }: ExecutionPollingDeps) {
  let timer: unknown
  let stopped = false
  let failures = 0
  let inFlight: Promise<void> | null = null

  /** One read at a time, so a manual retry never starts a second polling loop. */
  function load(): Promise<void> {
    inFlight ??= read().finally(() => { inFlight = null })
    return inFlight
  }

  async function read() {
    clock.clearTimeout(timer)
    try {
      const next = await getExecution(id)
      if (stopped) return
      const before = state.doc.value?.status
      state.doc.value = next
      state.error.value = null
      failures = 0
      state.lastPolledAt.value = clock.now()
      if (before && before !== next.status) announce(`Execução: ${STATUSES[next.status].label.toLowerCase()}`)
    }
    catch (error) {
      if (stopped) return
      state.error.value = asApiError(error)
      failures++
      if (state.error.value.kind === 'not_found') return
    }
    // An unreachable API is retried too, so the screen recovers by itself.
    const doc = state.doc.value
    if (state.error.value || (doc && isInProgress(doc))) timer = clock.setTimeout(load, pollDelay(failures))
  }

  function stop() {
    stopped = true
    clock.clearTimeout(timer)
  }

  return { load, stop }
}
