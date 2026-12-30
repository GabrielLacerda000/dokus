// File checks and the submission behind the dropzone. No Nuxt imports.
import { messageFor, type ErrorCode, type ErrorParams } from '../api/messages'
import type { DocumentRecord } from '../../shared/types/documents'
import { asApiError, type Cell } from './common'
import { rereadAfterRefusal } from './limits'

export type UploadState = 'idle' | 'dragging' | 'uploading' | 'error'

export interface UploadDeps {
  uploadDocument: (file: File) => Promise<DocumentRecord>
  /** The server's file size limit; unknown when it could not be fetched. */
  maxBytes: () => number | undefined
  /** Whether the server is known to refuse new Executions for now. */
  budgetExhausted: () => boolean
  reloadLimits: () => unknown
  state: {
    state: Cell<UploadState>
    file: Cell<{ name: string, size?: number } | null>
    error: Cell<{ title: string, text: string }>
  }
  accepted: (doc: DocumentRecord) => void | Promise<unknown>
  /** A submission that could not be read or sent; refusals by the file checks are not reported. */
  failed: (error: { title: string, text: string }, name: string) => void
}

export function createUpload({ uploadDocument, maxBytes, budgetExhausted, reloadLimits, state, accepted, failed }: UploadDeps) {
  const busy = () => state.state.value === 'uploading'
  const notAcceptingFiles = () => busy() || budgetExhausted()

  function fail(error: { title: string, text: string }) {
    state.error.value = error
    state.state.value = 'error'
  }

  /** `read` produces the file to send; a sample has to be downloaded first. */
  async function send(name: string, read: () => Promise<File>) {
    if (notAcceptingFiles()) return
    state.file.value = { name }
    state.state.value = 'uploading'
    try {
      const picked = await read()
      state.file.value = { name, size: picked.size }
      const doc = await uploadDocument(picked)
      state.state.value = 'idle'
      await accepted(doc)
    }
    catch (e) {
      const { title, text } = asApiError(e)
      fail({ title, text })
      failed({ title, text }, name)
      rereadAfterRefusal(e, reloadLimits)
    }
  }

  const refuse = (code: ErrorCode, params: ErrorParams) => fail(messageFor(code, params))

  function handleFiles(list?: ArrayLike<File> | null) {
    if (notAcceptingFiles() || !list?.length) return
    if (list.length > 1) return refuse('too_many_files', { count: list.length })
    const f = list[0]!
    const extension = (f.name.split('.').pop() ?? '').toLowerCase()
    if (extension !== 'pdf' && extension !== 'txt') return refuse('unsupported_file_type', { filename: f.name })
    const limit = maxBytes()
    if (limit !== undefined && f.size > limit) return refuse('file_too_large', { max_bytes: limit, filename: f.name, size: f.size })
    if (f.size === 0) return refuse('empty_file', { filename: f.name })
    send(f.name, async () => f)
  }

  function setDragging(dragging: boolean) {
    if (notAcceptingFiles()) return
    if (dragging) state.state.value = 'dragging'
    else if (state.state.value === 'dragging') state.state.value = 'idle'
  }

  return { handleFiles, setDragging, send }
}
