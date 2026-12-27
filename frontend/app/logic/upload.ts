// File checks and the submission behind the dropzone. No Nuxt imports.
import type { DocumentRecord } from '../../shared/types/documents'
import { formatSize } from '../utils/format'
import { asApiError, type Cell } from './common'

const MAX_BYTES = 10 * 1024 * 1024

export type UploadState = 'idle' | 'dragging' | 'uploading' | 'error'

export interface UploadDeps {
  uploadDocument: (file: File) => Promise<DocumentRecord>
  state: {
    state: Cell<UploadState>
    file: Cell<{ name: string, size?: number } | null>
    error: Cell<{ title: string, text: string }>
  }
  accepted: (doc: DocumentRecord) => void | Promise<unknown>
  /** A submission that could not be read or sent; refusals by the file checks are not reported. */
  failed: (error: { title: string, text: string }, name: string) => void
}

export function createUpload({ uploadDocument, state, accepted, failed }: UploadDeps) {
  const busy = () => state.state.value === 'uploading'

  function fail(title: string, text: string) {
    state.error.value = { title, text }
    state.state.value = 'error'
  }

  /** `read` produces the file to send; a sample has to be downloaded first. */
  async function send(name: string, read: () => Promise<File>) {
    if (busy()) return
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
      fail(title, text)
      failed({ title, text }, name)
    }
  }

  function handleFiles(list?: ArrayLike<File> | null) {
    if (busy() || !list?.length) return
    if (list.length > 1) return fail('Envie um arquivo por vez', `Você selecionou ${list.length} arquivos. O Dokus analisa um documento por execução.`)
    const f = list[0]!
    const extension = (f.name.split('.').pop() ?? '').toLowerCase()
    if (extension !== 'pdf' && extension !== 'txt') return fail('Formato não aceito', `“${f.name}” não é PDF nem TXT. Exporte o documento como PDF com texto selecionável ou como TXT.`)
    if (f.size > MAX_BYTES) return fail('Arquivo acima do limite', `“${f.name}” tem ${formatSize(f.size)}. O limite é 10 MB; divida o documento ou reduza as imagens.`)
    if (f.size === 0) return fail('Arquivo vazio', `“${f.name}” não tem conteúdo. Confira se o arquivo foi salvo corretamente.`)
    send(f.name, async () => f)
  }

  function setDragging(dragging: boolean) {
    if (busy()) return
    if (dragging) state.state.value = 'dragging'
    else if (state.state.value === 'dragging') state.state.value = 'idle'
  }

  return { handleFiles, setDragging, send }
}
