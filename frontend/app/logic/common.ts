import { ApiError, unavailable } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'
import { MAX_POLL_MS, POLL_MS } from '../utils/documents'

/** A mutable value the screens watch; a Vue ref fits. */
export interface Cell<T> { value: T }

export const asApiError = (error: unknown) => error instanceof ApiError ? error : unavailable()

export const isInProgress = (d: DocumentRecord) => d.status === 'pending' || d.status === 'running'

/** How long to wait before the next poll: twice as long after each consecutive failed read. */
export const pollDelay = (failures: number) => Math.min(POLL_MS * 2 ** failures, MAX_POLL_MS)
