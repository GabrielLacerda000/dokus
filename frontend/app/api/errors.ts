import { API_ERROR_CODES, messageFor, type ApiErrorCode, type ErrorCode, type ErrorParams } from './messages'

/**
 * `rejected`: the API refused the request. `not_found`: there is no such resource.
 * `unavailable`: the API could not be reached or broke. `busy`: it turned an upload away for now.
 * `conflict`: the Execution is no longer in the state the request needs.
 */
export type ApiErrorKind = 'rejected' | 'not_found' | 'unavailable' | 'busy' | 'conflict'

/** Carries the Portuguese message the screens show. */
export class ApiError extends Error {
  readonly title: string
  readonly text: string

  constructor(readonly kind: ApiErrorKind, readonly code: ErrorCode, params?: ErrorParams) {
    const { title, text } = messageFor(code, params)
    super(title)
    this.title = title
    this.text = text
  }
}

/** The code and parameters of a deliberate refusal; nothing for any other body. */
function refusalOf(detail: unknown): { code: ApiErrorCode, params?: ErrorParams } | undefined {
  const found = detail as { code?: ApiErrorCode, params?: ErrorParams } | null | undefined
  return found?.code && API_ERROR_CODES.includes(found.code) ? { code: found.code, params: found.params } : undefined
}

export const unavailable = () => new ApiError('unavailable', 'unreachable')

/** An upload with no answer: the server may have received it all the same. */
export const unconfirmedUpload = () => new ApiError('unavailable', 'upload_unconfirmed')

/** The Execution is not in the status the request needs. */
export const conflict = (detail: unknown) => new ApiError('conflict', refusalOf(detail)?.code ?? 'state_changed')

/**
 * A refused read says nothing about a file. Only the statuses in `missing` mean there is no such
 * resource; anything else (a 429, say) may pass, so it is reported as unavailable and retried.
 */
export const readError = (missing: number[]) => (status: number, detail?: unknown) =>
  missing.includes(status) ? new ApiError('not_found', refusalOf(detail)?.code ?? 'not_found') : unavailable()

export function reprocessError(status: number, detail: unknown): ApiError {
  if (status === 409) return conflict(detail)
  // The only 429 with a code: the Usage budget, which retrying at once does not solve.
  const refusal = status === 429 ? refusalOf(detail) : undefined
  return refusal ? new ApiError('rejected', refusal.code) : readError([404])(status, detail)
}

export function uploadError(status: number, detail: unknown): ApiError {
  if (status >= 500) return unavailable()
  const refusal = refusalOf(detail)
  if (refusal) return new ApiError('rejected', refusal.code, refusal.params)
  // A 408 or 429 without a code: the refusal is about the moment, not the file.
  if (status === 408 || status === 429) return new ApiError('busy', 'upload_busy')
  return new ApiError('rejected', 'upload_refused')
}
