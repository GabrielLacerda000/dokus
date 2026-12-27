import { describe, expect, it } from 'vitest'
import { createExecutionPolling } from '../app/logic/executionPolling'
import type { ApiError } from '../app/api/errors'
import type { DocumentRecord, ExecutionStatus } from '../shared/types/documents'
import { documentRead, fakeApi, fakeClock, settle } from './fakes'

/** The reply every read of an Execution consumes. */
const reread = (status: ExecutionStatus) =>
  ({ body: { document_id: 'd1', status, document_type: 'invoice', issues: [], completed_at: null } })

/** The first read also consumes its Document. */
const read = (status: ExecutionStatus) => [reread(status), { body: documentRead() }]

function setup() {
  const network = fakeApi()
  const clock = fakeClock()
  const state = {
    doc: { value: undefined as DocumentRecord | undefined },
    error: { value: null as ApiError | null },
    lastPolledAt: { value: undefined as Date | undefined },
  }
  const announced: string[] = []
  const polling = createExecutionPolling({
    id: 'e1',
    getExecution: network.api.getExecution,
    state,
    announce: text => announced.push(text),
    clock,
  })
  return { network, clock, state, announced, polling }
}

describe('following an Execution', () => {
  it('reads again every 1.5 s and stops once it is no longer in progress', async () => {
    const { network, clock, state, announced, polling } = setup()
    network.reply(...read('pending'), reread('running'), reread('completed'))
    await polling.load()
    expect(state.doc.value?.status).toBe('pending')
    expect(state.lastPolledAt.value).toEqual(clock.now())

    await clock.advance(1500)
    await clock.advance(1500)

    expect(state.doc.value?.status).toBe('completed')
    expect(announced).toEqual(['Execução: em andamento', 'Execução: concluído'])
    expect(clock.pending()).toBe(0)
  })

  it('retries after an error and recovers', async () => {
    const { network, clock, state, polling } = setup()
    network.reply({ status: 500 }, ...read('completed'))
    await polling.load()
    expect(state.error.value).toMatchObject({ kind: 'unavailable' })

    await clock.advance(3000)

    expect(state.error.value).toBeNull()
    expect(state.doc.value?.status).toBe('completed')
  })

  it('waits twice as long after each failed read, up to 30 s', async () => {
    const { network, clock, polling } = setup()
    network.reply(...Array.from({ length: 7 }, () => ({ status: 500 })))
    await polling.load()

    for (const [reads, wait] of [3000, 6000, 12_000, 24_000, 30_000, 30_000].entries()) {
      await clock.advance(wait - 1)
      expect(network.urls()).toHaveLength(reads + 1)
      await clock.advance(1)
      expect(network.urls()).toHaveLength(reads + 2)
    }
  })

  it('goes back to 1.5 s once a read succeeds', async () => {
    const { network, clock, state, polling } = setup()
    network.reply({ status: 500 }, { status: 500 }, ...read('running'), { status: 500 }, reread('completed'))
    await polling.load()
    await clock.advance(3000)
    await clock.advance(6000)
    expect(state.doc.value?.status).toBe('running')

    await clock.advance(1500)
    expect(state.error.value).toMatchObject({ kind: 'unavailable' })

    await clock.advance(3000)
    expect(state.doc.value?.status).toBe('completed')
  })

  it('stops on "not found"', async () => {
    const { network, clock, state, polling } = setup()
    network.reply({ status: 404 })

    await polling.load()

    expect(state.error.value).toMatchObject({ kind: 'not_found' })
    expect(clock.pending()).toBe(0)
  })

  it('runs one loop even when a retry is asked for during a read', async () => {
    const { network, clock, polling } = setup()
    const answer = network.hold()
    const first = polling.load()
    const second = polling.load()
    const [execution, document] = read('running')
    network.reply(document!)
    answer(execution!)
    await Promise.all([first, second])

    expect(network.urls()).toHaveLength(2)
    expect(clock.pending()).toBe(1)
  })

  it('ignores the answer and stops once the screen is left', async () => {
    const { network, clock, state, polling } = setup()
    const answer = network.hold()
    const reading = polling.load()
    const [execution, document] = read('running')
    network.reply(document!)

    polling.stop()
    answer(execution!)
    await reading
    await settle()

    expect(state.doc.value).toBeUndefined()
    expect(clock.pending()).toBe(0)
  })
})
