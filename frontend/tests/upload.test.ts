import { describe, expect, it, vi } from 'vitest'
import { createUpload, type UploadState } from '../app/logic/upload'
import type { DocumentRecord } from '../shared/types/documents'
import { documentRead, fakeApi, settle } from './fakes'

/** A dropzone; leaving the screen and coming back gives a new one over the same API. */
function setup(network = fakeApi(), maxBytes: number | null = 10 * 1024 * 1024, exhausted = false) {
  const state = {
    state: { value: 'idle' as UploadState },
    file: { value: null as { name: string, size?: number } | null },
    error: { value: { title: '', text: '' } },
  }
  const accepted: DocumentRecord[] = []
  const failures: string[] = []
  const rereads: unknown[] = []
  const upload = createUpload({
    uploadDocument: network.api.uploadDocument,
    maxBytes: () => maxBytes ?? undefined,
    budgetExhausted: () => exhausted,
    reloadLimits: () => { rereads.push(true) },
    state,
    accepted: (doc) => { accepted.push(doc) },
    failed: ({ title }, name) => failures.push(`${name}: ${title}`),
  })
  return { network, state, accepted, failures, rereads, upload }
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

    // Reading 10 MB can take longer than `settle` waits.
    await vi.waitFor(() => expect(network.urls()).toHaveLength(1))
  })

  it('checks the size against the limit the server applies', () => {
    const { network, state, upload } = setup(fakeApi(), 100)

    upload.handleFiles([file('grande.txt', 'a'.repeat(101))])

    expect(state.error.value.text).toMatch(/grande\.txt/)
    expect(network.urls()).toEqual([])
  })

  it('leaves the size to the server when the limit is unknown', async () => {
    const { network, upload } = setup(fakeApi(), null)
    network.reply({ status: 202, body: documentRead() })

    upload.handleFiles([file('grande.txt', 'a'.repeat(10 * MB + 1))])

    await vi.waitFor(() => expect(network.urls()).toEqual(['/api/documents']))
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
    expect(failures).toEqual(['contrato.txt: Sem resposta: o arquivo pode ter chegado'])
  })

  it('highlights the dropzone only while dragging', () => {
    const { state, upload } = setup()

    upload.setDragging(true)
    expect(state.state.value).toBe('dragging')
    upload.setDragging(false)
    expect(state.state.value).toBe('idle')
  })
})

describe('submitting again', () => {
  const keys = (network: ReturnType<typeof fakeApi>) =>
    network.requests.map(r => new Headers(r.init?.headers).get('Idempotency-Key'))
  const noAnswer = () => new TypeError('fetch failed')
  const accept = () => ({ status: 202, body: documentRead() })

  /** Each call is a new pick: the browser hands over a new `File` every time. */
  async function submit(upload: ReturnType<typeof setup>['upload'], ...picked: [name?: string, content?: string]) {
    upload.handleFiles([file(...picked)])
    await settle()
  }

  it.each([
    ['no connection', noAnswer()],
    ['a server error', { status: 500 }],
  ])('tells the person the file may have arrived after %s', async (_case, reply) => {
    const { network, state, upload } = setup()
    network.reply(reply)

    await submit(upload)

    expect(state.error.value.title).toMatch(/pode ter chegado/)
    expect(state.error.value.text).toMatch(/confira a lista/i)
  })

  it('sends the same key until the file gets an answer, even from another screen', async () => {
    const { network, upload } = setup()
    network.reply(noAnswer(), { status: 502 }, accept())

    await submit(upload)
    await submit(upload)
    await submit(setup(network).upload)

    const [first] = keys(network)
    expect(first).toMatch(/^[0-9a-f]{32}$/)
    expect(keys(network)).toEqual([first, first, first])
  })

  it('shares the key with an attempt still on its way', async () => {
    const { network, upload } = setup()
    network.hold()
    network.hold()

    await submit(upload)
    await submit(setup(network).upload)

    expect(keys(network)[1]).toBe(keys(network)[0])
  })

  it.each([408, 429])('keeps the key after a %i, a refusal that passes, and says to send again', async (status) => {
    const { network, state, upload } = setup()
    network.reply({ status, body: { detail: 'x' } }, accept())

    await submit(upload)
    expect(state.error.value.title).toBe('Envio não atendido agora')
    expect(state.error.value.text).toMatch(/envie o mesmo arquivo/i)
    await submit(upload)

    const [first, second] = keys(network)
    expect(second).toBe(first)
  })

  it.each([
    ['accepted', accept()],
    ['refused', { status: 422, body: { detail: { code: 'empty_text', message: 'x', params: {} } } }],
  ])('sends a new key once the file was %s', async (_case, answer) => {
    const { network, upload } = setup()
    network.reply(noAnswer(), answer, accept())

    await submit(upload)
    await submit(upload)
    await submit(upload)

    const [first, second, third] = keys(network)
    expect(second).toBe(first)
    expect(third).not.toBe(first)
  })

  it.each([
    ['name', 'outro.txt', 'conteudo'],
    ['content of the same size', 'contrato.txt', 'CONTEUDO'],
  ])('sends a new key for a file with another %s', async (_case, name, content) => {
    const { network, upload } = setup()
    network.reply(noAnswer(), noAnswer(), accept())

    await submit(upload)
    await submit(upload, name, content)
    await submit(upload)

    const [first, other, again] = keys(network)
    expect(other).not.toBe(first)
    expect(again).toBe(first)
  })
})

describe('the usage budget', () => {
  const refused = { status: 429, body: { detail: { code: 'usage_budget_exhausted', message: 'x', params: {} } } }

  it('refusing an upload is stated as such, and the limits are read again', async () => {
    const { network, state, rereads, upload } = setup()
    network.reply(refused)

    upload.handleFiles([file()])
    await settle()

    expect(state.error.value.title).toBe('Limite diário de uso atingido')
    expect(rereads).toHaveLength(1)
  })

  it('leaves the limits alone on any other failure', async () => {
    const { network, rereads, upload } = setup()
    network.reply({ status: 500 })

    upload.handleFiles([file()])
    await settle()

    expect(rereads).toEqual([])
  })

  it('once known to be exhausted, lets no file or sample be sent', async () => {
    const { network, state, upload } = setup(fakeApi(), 10 * MB, true)

    upload.handleFiles([file()])
    await upload.send('exemplo.txt', async () => file())
    upload.setDragging(true)

    expect(network.urls()).toEqual([])
    expect(state.state.value).toBe('idle')
  })
})
