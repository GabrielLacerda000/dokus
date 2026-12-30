import { describe, expect, it } from 'vitest'
import { createDokusApi } from '../app/api/client'

type Reply = { status?: number, body?: unknown }

/** Stands in for the network: answers each request with the next reply and records it. */
function fakeFetch(...replies: (Reply | Error)[]) {
  const requests: { url: string, init?: RequestInit }[] = []
  const fetch = async (url: string, init?: RequestInit) => {
    requests.push({ url, init })
    const reply = replies.shift()
    if (!reply) throw new Error(`unexpected request: ${url}`)
    if (reply instanceof Error) throw reply
    return new Response(JSON.stringify(reply.body ?? {}), { status: reply.status ?? 200 })
  }
  return { fetch, requests }
}

const refusal = (code: string, params: Record<string, unknown> = {}) => ({ detail: { code, message: 'x', params } })

const documentRead = (over: Record<string, unknown> = {}) => ({
  id: 'd1', filename: 'fatura.pdf', mime_type: 'application/pdf', document_type: 'invoice',
  status: 'completed', execution_id: 'e1', created_at: '2026-12-20T10:00:00Z', ...over,
})

describe('listDocuments', () => {
  it('returns the Documents of every page', async () => {
    const { fetch, requests } = fakeFetch(
      { body: { items: [documentRead()], next_cursor: 'a b=' } },
      { body: { items: [documentRead({ id: 'd2', execution_id: 'e2', document_type: null, status: 'pending', mime_type: 'text/plain' })], next_cursor: null } },
    )

    const documents = await createDokusApi(fetch).listDocuments()

    expect(requests.map(r => r.url)).toEqual(['/api/documents?limit=200', '/api/documents?limit=200&cursor=a%20b%3D'])
    expect(documents).toMatchObject([
      { id: 'd1', executionId: 'e1', filename: 'fatura.pdf', extension: 'pdf', documentType: 'invoice', classified: true, status: 'completed', createdAt: new Date('2026-12-20T10:00:00Z') },
      { id: 'd2', executionId: 'e2', extension: 'txt', documentType: 'unknown', classified: false, status: 'pending' },
    ])
  })
})

describe('uploadDocument', () => {
  const file = new File(['conteudo'], 'contrato.txt', { type: 'text/plain' })

  it('sends the file and returns the Document with its pending Execution', async () => {
    const { fetch, requests } = fakeFetch({ status: 202, body: documentRead({ status: 'pending', document_type: null }) })

    const document = await createDokusApi(fetch).uploadDocument(file)

    expect(requests[0]).toMatchObject({ url: '/api/documents', init: { method: 'POST' } })
    const sent = (requests[0]!.init!.body as FormData).get('file') as File
    expect([sent.name, await sent.text()]).toEqual(['contrato.txt', 'conteudo'])
    expect(document).toMatchObject({ executionId: 'e1', status: 'pending' })
  })

  it.each([
    [422, 'unsupported_file_type', 'Formato não aceito'],
    [413, 'file_too_large', 'Arquivo acima do limite'],
    [413, 'text_too_long', 'Texto longo demais'],
    [422, 'pdf_without_text', 'PDF sem texto selecionável'],
    [422, 'pdf_unreadable', 'PDF ilegível'],
    [422, 'empty_text', 'Arquivo sem texto'],
  ])('explains a %i "%s" rejection in Portuguese', async (status, code, title) => {
    const { fetch } = fakeFetch({ status, body: refusal(code) })

    await expect(createDokusApi(fetch).uploadDocument(file)).rejects.toMatchObject({ kind: 'rejected', title, text: expect.stringMatching(/\S/) })
  })

  it('fills in the limit the server applied', async () => {
    const { fetch } = fakeFetch({ status: 413, body: refusal('file_too_large', { max_bytes: 2 * 1048576 }) })

    await expect(createDokusApi(fetch).uploadDocument(file)).rejects.toMatchObject({ text: expect.stringContaining('2 MB') })
  })

  it.each([
    ['a code it does not know', refusal('something_new')],
    ['a request validation error', { detail: [{ loc: ['header'], msg: 'too long' }] }],
    ['no body', {}],
  ])('falls to a generic message on %s', async (_case, body) => {
    const { fetch } = fakeFetch({ status: 422, body })

    await expect(createDokusApi(fetch).uploadDocument(file)).rejects.toMatchObject({ kind: 'rejected', title: 'Arquivo recusado' })
  })
})

describe('a spent usage budget', () => {
  const spent = { status: 429, body: refusal('usage_budget_exhausted') }
  const expected = { kind: 'rejected', code: 'usage_budget_exhausted', title: 'Limite diário de uso atingido' }

  it('refuses an upload, which is not a busy server', async () => {
    const { fetch } = fakeFetch(spent)

    await expect(createDokusApi(fetch).uploadDocument(new File(['x'], 'a.txt'))).rejects.toMatchObject(expected)
  })

  it('refuses a reprocess, which is not an unreachable server', async () => {
    const { fetch } = fakeFetch(spent)

    await expect(createDokusApi(fetch).reprocess('d1')).rejects.toMatchObject(expected)
  })
})

describe('an unreachable API', () => {
  it.each([
    ['the network fails', new TypeError('fetch failed')],
    ['the server answers 500', { status: 500 }],
  ])('is reported as unavailable when %s, not as an empty list', async (_case, reply) => {
    const { fetch } = fakeFetch(reply)

    await expect(createDokusApi(fetch).listDocuments()).rejects.toMatchObject({ kind: 'unavailable' })
  })
})

const executionRead = (over: Record<string, unknown> = {}) => ({
  id: 'e1', document_id: 'd1', status: 'completed', document_type: 'invoice', issues: [], error: null,
  created_at: '2026-12-20T10:00:00Z', completed_at: null, ...over,
})

describe('getExecution', () => {
  const read = async (execution: Record<string, unknown>) => {
    const { fetch, requests } = fakeFetch({ body: executionRead(execution) }, { body: documentRead() })
    const record = await createDokusApi(fetch).getExecution(String(execution.id ?? 'e1'))
    return { record, urls: requests.map(r => r.url) }
  }

  it('combines the Execution with its Document', async () => {
    const { record, urls } = await read({
      status: 'awaiting_review',
      issues: [{ field: 'end_date', reason: 'end date before start date', extracted_value: '2023-09-01' }],
    })

    expect(urls).toEqual(['/api/executions/e1', '/api/documents/d1'])
    expect(record).toMatchObject({ id: 'd1', executionId: 'e1', filename: 'fatura.pdf', status: 'awaiting_review', errors: { end_date: 'end date before start date' } })
  })

  it('reports the status and times of the Execution asked for, not of the latest one', async () => {
    const { record } = await read({ id: 'e0', status: 'failed', completed_at: '2026-12-20T10:01:00Z' })

    expect(record).toMatchObject({ executionId: 'e0', status: 'failed', finishedAt: new Date('2026-12-20T10:01:00Z') })
  })

  it.each([404, 422])('reports an unknown id (%i) as not found', async (status) => {
    const { fetch } = fakeFetch({ status, body: { detail: 'x' } })

    await expect(createDokusApi(fetch).getExecution('nope')).rejects.toMatchObject({ kind: 'not_found' })
  })

  // Only the status is known, so no step claims more progress than it implies.
  it.each([
    ['pending', 'queue:active processing:pending review:pending finalize:pending'],
    ['running', 'queue:done processing:active review:pending finalize:pending'],
    ['awaiting_review', 'queue:done processing:done review:waiting finalize:pending'],
    ['completed', 'queue:done processing:done finalize:done'],
    ['rejected', 'queue:done processing:done review:done finalize:skipped'],
    ['failed', 'queue:done processing:failed finalize:skipped'],
  ])('derives the pipeline of a %s Execution from its status', async (status, expected) => {
    const { record } = await read({ status })

    expect(record.steps.map(s => `${s.key}:${s.state}`).join(' ')).toBe(expected)
  })
})

describe('a request the API never answers', () => {
  const hang = (_url: string, init?: RequestInit) => new Promise<Response>((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(init.signal!.reason))
  })

  it('gives up and reports the API as unavailable', async () => {
    const api = createDokusApi(hang, { timeoutMs: 10 })

    await expect(api.listDocuments()).rejects.toMatchObject({ kind: 'unavailable' })
  }, 1000)
})

describe('a refused read', () => {
  it('reports a 429 on an Execution read as unavailable, and reads it once it passes', async () => {
    const { fetch } = fakeFetch({ status: 429 }, { body: executionRead() }, { body: documentRead() })
    const api = createDokusApi(fetch)

    await expect(api.getExecution('e1')).rejects.toMatchObject({ kind: 'unavailable' })
    await expect(api.getExecution('e1')).resolves.toMatchObject({ executionId: 'e1', status: 'completed' })
  })

  it.each([401, 403, 408, 409, 429])('does not report an Execution as missing on a %i', async (status) => {
    const { fetch } = fakeFetch({ status })

    await expect(createDokusApi(fetch).getExecution('e1')).rejects.toMatchObject({ kind: 'unavailable' })
  })

  it.each([404, 422, 429])('says the API is unavailable, not that a file was refused, on a %i from the list', async (status) => {
    const { fetch } = fakeFetch({ status, body: { detail: 'x' } })

    await expect(createDokusApi(fetch).listDocuments()).rejects.toMatchObject({ kind: 'unavailable', title: 'Sem conexão com a API' })
  })
})

describe('following an Execution', () => {
  it('reads its Document only once, and everything else on each read', async () => {
    const { fetch, requests } = fakeFetch(
      { body: executionRead({ status: 'running', document_type: null }) },
      { body: documentRead({ status: 'running', document_type: null }) },
      { body: executionRead({ status: 'awaiting_review', issues: [{ field: 'total', reason: 'totals differ' }] }) },
    )
    const api = createDokusApi(fetch)

    await api.getExecution('e1')
    const second = await api.getExecution('e1')

    expect(requests.map(r => r.url)).toEqual(['/api/executions/e1', '/api/documents/d1', '/api/executions/e1'])
    expect(second).toMatchObject({
      id: 'd1', filename: 'fatura.pdf', extension: 'pdf', createdAt: new Date('2026-12-20T10:00:00Z'),
      status: 'awaiting_review', documentType: 'invoice', classified: true, errors: { total: 'totals differ' },
    })
  })

  it('reads the Document again after a failed read', async () => {
    const { fetch, requests } = fakeFetch(
      { body: executionRead() }, { status: 500 },
      { body: executionRead() }, { body: documentRead() },
    )
    const api = createDokusApi(fetch)

    await expect(api.getExecution('e1')).rejects.toMatchObject({ kind: 'unavailable' })
    await expect(api.getExecution('e1')).resolves.toMatchObject({ filename: 'fatura.pdf' })
    expect(requests.map(r => r.url)).toEqual(['/api/executions/e1', '/api/documents/d1', '/api/executions/e1', '/api/documents/d1'])
  })
})

describe('a Review', () => {
  it('sends the Decision and reports the new status', async () => {
    const { fetch, requests } = fakeFetch({ status: 202, body: executionRead({ status: 'running' }) })

    const outcome = await createDokusApi(fetch).submitReview('e1', { decision: 'reject', reason: 'duplicado' })

    expect(outcome).toEqual({ status: 'running' })
    expect(requests[0]).toMatchObject({ url: '/api/executions/e1/review', init: { method: 'POST', body: '{"decision":"reject","reason":"duplicado"}' } })
  })

  it('returns the Issues that refused the Corrections', async () => {
    const issues = [{ field: 'end_date', reason: 'end date must be after start date' }]
    const { fetch } = fakeFetch({ status: 422, body: { detail: { issues } } })

    await expect(createDokusApi(fetch).submitReview('e1', { decision: 'approve' })).resolves.toEqual({ issues })
  })

  it('reports a request the API would not take with a generic message', async () => {
    const { fetch } = fakeFetch({ status: 422, body: { detail: [{ msg: 'too long' }] } })

    await expect(createDokusApi(fetch).submitReview('e1', { decision: 'approve' })).rejects.toMatchObject({ kind: 'rejected', title: 'Pedido não aceito' })
  })

  it('reports a Decision taken elsewhere as a conflict', async () => {
    const { fetch } = fakeFetch({ status: 409 })

    await expect(createDokusApi(fetch).submitReview('e1', { decision: 'approve' })).rejects.toMatchObject({ kind: 'conflict' })
  })
})

describe('reprocess', () => {
  it('returns the new Execution', async () => {
    const { fetch, requests } = fakeFetch({ status: 202, body: executionRead({ id: 'e2', status: 'pending' }) })

    await expect(createDokusApi(fetch).reprocess('d1')).resolves.toBe('e2')
    expect(requests[0]).toMatchObject({ url: '/api/documents/d1/executions', init: { method: 'POST' } })
  })

  it('says when the Document already has one in progress', async () => {
    const { fetch } = fakeFetch({ status: 409, body: refusal('execution_in_progress') })

    await expect(createDokusApi(fetch).reprocess('d1')).rejects.toMatchObject({ kind: 'conflict', title: 'Já há uma execução em andamento' })
  })
})
