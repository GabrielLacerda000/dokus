import { ApiError, unavailable } from '../api/errors'
import type { DocumentRecord } from '../../shared/types/documents'

/** A mutable value the screens watch; a Vue ref fits. */
export interface Cell<T> { value: T }

export const asApiError = (error: unknown) => error instanceof ApiError ? error : unavailable()

export const isInProgress = (d: DocumentRecord) => d.status === 'pending' || d.status === 'running'
