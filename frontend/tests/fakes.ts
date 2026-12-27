import { createDokusApi } from '../app/api/client'

export type Reply = { status?: number, body?: unknown }

/**
 * Stands in for the network: answers each request with the next reply and records it.
 * A reply may be a promise, to keep a request in flight until the test answers it.
 */
export function fakeApi() {
  const requests: { url: string, init?: RequestInit }[] = []
  const replies: (Reply | Error | Promise<Reply>)[] = []
  const api = createDokusApi(async (url, init) => {
    requests.push({ url, init })
    if (!replies.length) throw new Error(`unexpected request: ${url}`)
    const reply = await replies.shift()!
    if (reply instanceof Error) throw reply
    return new Response(JSON.stringify(reply.body ?? {}), { status: reply.status ?? 200 })
  })
  return {
    api,
    requests,
    urls: () => requests.map(r => r.url),
    reply: (...next: (Reply | Error | Promise<Reply>)[]) => { replies.push(...next) },
    /** A reply the test sends later. */
    hold(): (reply: Reply) => void {
      let send!: (reply: Reply) => void
      replies.push(new Promise<Reply>((resolve) => { send = resolve }))
      return send
    },
  }
}

/** Lets every answered request reach its caller. */
export const settle = () => new Promise<void>(resolve => setTimeout(resolve, 5))

/** A clock that only moves when the test says so. */
export function fakeClock(start = '2026-12-20T10:00:00Z') {
  let time = new Date(start).getTime()
  let lastHandle = 0
  const timers = new Map<number, { at: number, run: () => void }>()
  return {
    now: () => new Date(time),
    setTimeout(run: () => void, ms: number) {
      timers.set(++lastHandle, { at: time + ms, run })
      return lastHandle
    },
    clearTimeout(handle: unknown) { timers.delete(handle as number) },
    pending: () => timers.size,
    /** Moves time forward, running what falls due and waiting for it to settle. */
    async advance(ms: number) {
      const end = time + ms
      for (;;) {
        const next = [...timers].filter(([, t]) => t.at <= end).sort(([, a], [, b]) => a.at - b.at)[0]
        if (!next) break
        timers.delete(next[0])
        time = next[1].at
        next[1].run()
        await settle()
      }
      time = end
    },
  }
}

/** A tab the test hides and shows. */
export function fakeVisibility() {
  let hidden = false
  const listeners = new Set<() => void>()
  return {
    isHidden: () => hidden,
    onChange(listener: () => void) {
      listeners.add(listener)
      return () => { listeners.delete(listener) }
    },
    listeners: () => listeners.size,
    set(next: boolean) {
      hidden = next
      for (const listener of [...listeners]) listener()
    },
  }
}

export const documentRead = (over: Record<string, unknown> = {}) => ({
  id: 'd1', filename: 'fatura.pdf', mime_type: 'application/pdf', document_type: 'invoice',
  status: 'completed', execution_id: 'e1', created_at: '2026-12-20T10:00:00Z', ...over,
})
