import { describe, expect, it } from 'vitest'
import { createUpload, type UploadState } from '../app/logic/upload'
import type { DocumentRecord } from '../shared/types/documents'
import { documentRead, fakeApi, settle } from './fakes'

function setup() {
  const network = fakeApi()
  const state = {
    state: { value: 'idle' as UploadState },
    file: { value: null as { name: string, size?: number } | null },
    error: { value: { title: '', text: '' } },
  }
  const accepted: DocumentRecord[] = []
  const failures: string[] = []
  const upload = createUpload({
    uploadDocument: network.api.uploadDocument,
    state,
    accepted: (doc) => { accepted.push(doc) },
    failed: ({ title }, name) => failures.push(`${name}: ${title}`),
  })
  return { network, state, accepted, failures, upload }
}

const file = (name = 'contrato.txt', content = 'conteudo') => new File([content], name)
const MB = 1024 * 1024

describe('file checks', () => {
  it.each([
    ['more than one file', [file(), file()], 'Envie um arquivo por vez', /2 arquivos/],
    ['another format', [file('foto.png')], 'Formato não aceito', /foto\.png/],
    ['a name without extension', [file('contrato')], 'Formato não aceito', /contrato/],
    ['more than 10 MB', [file('grande.pdf', 'a'.repeat(10 * MB + 1))], 'Arquivo acima do limite', /grande\.pdf.*10,0 MB/],
    ['an empty file', [file('vazio.txt', '')], 'Arquivo vazio', /vazio\.txt/],
  ])('refuses %s without sending anything', async (_case, files, title, text) => {
    const { network, state, upload } = setup()

    upload.handleFiles(files)
    await settle()

    expect(state.state.value).toBe('error')
    expect(state.error.value).toEqual({ title, text: expect.stringMatching(text) })
    expect(network.urls()).toEqual([])
  })

  it.each(['contrato.TXT', 'fatura.pdf'])('accepts %s', async (name) => {
    const { network, upload } = setup()
    network.reply({ status: 202, body: documentRead() })

    upload.handleFiles([file(name)])
    await settle()

    expect(network.urls()).toEqual(['/api/documents'])
  })

  it('accepts a file of exactly 10 MB', async () => {
    const { network, upload } = setup()
    network.reply({ status: 202, body: documentRead() })

    upload.handleFiles([file('limite.txt', 'a'.repeat(10 * MB))])
    await settle()

    expect(network.urls()).toHaveLength(1)
  })

  it.each([[null], [undefined], [[]]])('does nothing with %j', (files) => {
    const { state, upload } = setup()

    upload.handleFiles(files)

    expect(state.state.value).toBe('idle')
  })
})

describe('submitting a file', () => {
  it('shows the file while it is sent and hands over the Document accepted', async () => {
    const { network, state, accepted, upload } = setup()
    const answer = network.hold()

    upload.handleFiles([file()])
    await settle()
    expect(state.state.value).toBe('uploading')
    expect(state.file.value).toEqual({ name: 'contrato.txt', size: 8 })

    answer({ status: 202, body: documentRead({ status: 'pending' }) })
    await settle()

    expect(state.state.value).toBe('idle')
    expect(accepted).toMatchObject([{ executionId: 'e1' }])
  })

  it('ignores other files and drags while one is being sent', async () => {
    const { network, state, upload } = setup()
    network.hold()
    upload.handleFiles([file()])

    upload.handleFiles([file('outro.txt')])
    upload.setDragging(true)
    upload.send('exemplo.pdf', async () => file('exemplo.pdf'))
    await settle()

    expect(state.state.value).toBe('uploading')
    expect(state.file.value?.name).toBe('contrato.txt')
    expect(network.urls()).toHaveLength(1)
  })

  it('explains a failure and keeps the file name', async () => {
    const { network, state, failures, upload } = setup()
    network.reply(new TypeError('fetch failed'))

    upload.handleFiles([file()])
    await settle()

    expect(state.state.value).toBe('error')
    expect(failures).toEqual(['contrato.txt: Sem conexão com a API'])
  })

  it('highlights the dropzone only while dragging', () => {
    const { state, upload } = setup()

    upload.setDragging(true)
    expect(state.state.value).toBe('dragging')
    upload.setDragging(false)
    expect(state.state.value).toBe('idle')
  })
})
