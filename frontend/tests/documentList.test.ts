import { describe, expect, it } from 'vitest'
import { createDocumentList, type Notice } from '../app/logic/documentList'
import type { ApiError } from '../app/api/errors'
import type { DocumentRecord } from '../shared/types/documents'
import { documentRead, fakeApi, fakeClock, settle } from './fakes'

const page = (...items: Record<string, unknown>[]) => ({ body: { items: items.map(documentRead), next_cursor: null } })

function setup() {
  const network = fakeApi()
  const clock = fakeClock()
  const state = {
    documents: { value: [] as DocumentRecord[] },
    loaded: { value: false },
    listError: { value: null as ApiError | null },
  }
  const notices: Notice[] = []
  const opened: string[] = []
  const list = createDocumentList({
    listDocuments: network.api.listDocuments,
    state,
    notify: notice => notices.push(notice),
    open: doc => opened.push(`${doc.executionId}:${doc.status}`),
    clock,
  })
  return { network, clock, state, notices, opened, list }
}

describe('refreshing the list', () => {
  it('stores the Documents read', async () => {
    const { network, state, list } = setup()
    network.reply(page({}))

    await list.refresh()

    expect(state.documents.value).toMatchObject([{ id: 'd1' }])
    expect(state.loaded.value).toBe(true)
    expect(state.listError.value).toBeNull()
  })

  it('reads once more after the request in flight, however many callers asked meanwhile', async () => {
    const { network, state, list } = setup()
    const answer = network.hold()
    const first = list.refresh()
    const others = [list.refresh(), list.refresh()]
    await settle()
    expect(network.urls()).toHaveLength(1)

    network.reply(page({ id: 'd2' }))
    answer(page({ id: 'd1' }))
    await Promise.all([first, ...others])

    expect(network.urls()).toHaveLength(2)
    expect(state.documents.value).toMatchObject([{ id: 'd2' }])
  })

  it('keeps the Documents already loaded when a read fails, and clears the error on the next one', async () => {
    const { network, state, list } = setup()
    network.reply(page({}), { status: 500 }, page({}))
    await list.refresh()

    await list.refresh()
    expect(state.listError.value).toMatchObject({ kind: 'unavailable' })
    expect(state.documents.value).toHaveLength(1)

    await list.refresh()
    expect(state.listError.value).toBeNull()
  })
})

describe('completion notices', () => {
  it.each([
    ['awaiting_review', 'warning', 'Fluxo pausado para revisão', 'Revisar'],
    ['completed', 'success', 'Documento concluído', 'Ver resultado'],
    ['failed', 'danger', 'A execução falhou', 'Ver detalhes'],
  ])('announces an Execution in progress that becomes %s', async (status, tone, title, label) => {
    const { network, notices, opened, list } = setup()
    network.reply(page({ status: 'running' }), page({ status }))
    await list.refresh()

    await list.refresh()

    expect(notices).toMatchObject([{ tone, title, text: 'fatura.pdf', action: { label } }])
    notices[0]!.action!.run()
    expect(opened).toEqual([`e1:${status}`])
  })

  it('stays quiet about Executions that were not seen in progress, or were rejected', async () => {
    const { network, notices, list } = setup()
    network.reply(
      page({ status: 'completed' }, { id: 'd2', execution_id: 'e2', status: 'pending' }),
      page({ status: 'completed' }, { id: 'd2', execution_id: 'e2', status: 'rejected' }, { id: 'd3', execution_id: 'e3', status: 'failed' }),
    )
    await list.refresh()

    await list.refresh()

    expect(notices).toEqual([])
  })
})

describe('keeping the list current', () => {
  it('reads at once, then every 1.5 s while something is in progress', async () => {
    const { network, clock, list } = setup()
    network.reply(page({ status: 'pending' }), page({ status: 'completed' }))
    list.poll()
    await settle()
    expect(network.urls()).toHaveLength(1)

    await clock.advance(1499)
    expect(network.urls()).toHaveLength(1)
    await clock.advance(1)
    expect(network.urls()).toHaveLength(2)

    await clock.advance(60_000)
    expect(network.urls()).toHaveLength(2)
  })

  it('keeps retrying after a failed read', async () => {
    const { network, clock, state, list } = setup()
    network.reply(new TypeError('fetch failed'), page({}))
    list.poll()
    await settle()

    await clock.advance(3000)

    expect(state.loaded.value).toBe(true)
  })

  it('waits twice as long after each failed read, up to 30 s', async () => {
    const { network, clock, list } = setup()
    network.reply(...Array.from({ length: 7 }, () => ({ status: 500 })))
    list.poll()
    await settle()

    for (const [reads, wait] of [3000, 6000, 12_000, 24_000, 30_000, 30_000].entries()) {
      await clock.advance(wait - 1)
      expect(network.urls()).toHaveLength(reads + 1)
      await clock.advance(1)
      expect(network.urls()).toHaveLength(reads + 2)
    }
  })

  it('goes back to 1.5 s once a read succeeds', async () => {
    const { network, clock, state, list } = setup()
    network.reply({ status: 500 }, { status: 500 }, page({ status: 'running' }), { status: 500 }, page({}))
    list.poll()
    await settle()
    await clock.advance(3000)
    await clock.advance(6000)
    expect(state.documents.value).toMatchObject([{ status: 'running' }])

    await clock.advance(1500)
    expect(state.listError.value).toMatchObject({ kind: 'unavailable' })

    await clock.advance(3000)
    expect(state.documents.value).toMatchObject([{ status: 'completed' }])
  })

  it('returns to the 1.5 s pace at once when a manual retry succeeds, with a single loop', async () => {
    const { network, clock, list } = setup()
    network.reply({ status: 500 }, { status: 500 }, { status: 500 }, page({ status: 'running' }))
    list.poll()
    await settle()
    await clock.advance(3000)
    await clock.advance(6000)

    await list.refresh()
    expect(clock.pending()).toBe(1)

    network.reply(page({ status: 'completed' }))
    await clock.advance(1500)
    expect(network.urls()).toHaveLength(5)
  })
})
