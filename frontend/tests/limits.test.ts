import { describe, expect, it } from 'vitest'
import { ApiError } from '../app/api/errors'
import { describeLimits, loadLimits, rereadAfterRefusal, type Limits } from '../app/logic/limits'
import { fakeApi } from './fakes'

const fromServer = { body: { max_bytes: 10 * 1048576, max_characters: 60000, budget_exhausted: false } }

async function load(...replies: Parameters<ReturnType<typeof fakeApi>['reply']>) {
  const network = fakeApi()
  network.reply(...replies)
  const limits = { value: null as Limits | null }
  await loadLimits(network.api.getLimits, limits)
  return { network, limits: limits.value }
}

describe('limits', () => {
  it('come from the server and are stated with an approximate page count', async () => {
    const { network, limits } = await load(fromServer)

    expect(network.urls()).toEqual(['/api/limits'])
    expect(describeLimits(limits)).toEqual({
      size: '10 MB',
      text: '60.000 caracteres de texto (cerca de 20 páginas)',
      sentence: 'PDF ou TXT, até 10 MB e 60.000 caracteres de texto (cerca de 20 páginas)',
    })
  })

  it('follow what the server applies', async () => {
    const { limits } = await load({ body: { max_bytes: 2 * 1048576, max_characters: 3000, budget_exhausted: false } })

    expect(describeLimits(limits).sentence).toBe('PDF ou TXT, até 2 MB e 3.000 caracteres de texto (cerca de 1 página)')
  })

  it('say whether the usage budget is exhausted', async () => {
    const { limits } = await load({ body: { ...fromServer.body, budget_exhausted: true } })

    expect(limits?.budgetExhausted).toBe(true)
  })

  it.each([
    ['no connection', new TypeError('fetch failed')],
    ['a server error', { status: 500 }],
  ])('are left unstated after %s', async (_case, reply) => {
    const { limits } = await load(reply)

    expect(limits).toBeNull()
    expect(describeLimits(limits)).toEqual({ size: null, text: null, sentence: 'PDF ou TXT' })
  })
})

describe('a refusal', () => {
  const reread = (error: unknown) => {
    let times = 0
    rereadAfterRefusal(error, () => { times++ })
    return times
  }

  it('for the usage budget reads the limits again', () => {
    expect(reread(new ApiError('rejected', 'usage_budget_exhausted'))).toBe(1)
  })

  it.each([
    ['for anything else', new ApiError('busy', 'upload_busy')],
    ['that is not from the API', new TypeError('boom')],
  ])('%s does not', (_case, error) => {
    expect(reread(error)).toBe(0)
  })
})
