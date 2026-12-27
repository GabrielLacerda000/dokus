// The timing both polling loops share: one read at a time, one timer, back-off, hidden tab.
import { MAX_POLL_MS, POLL_MS } from '../utils/documents'
import type { Clock } from './clock'
import type { Visibility } from './visibility'

export interface PollerDeps {
  /** What a due poll does. */
  tick: () => void
  clock: Clock
  visibility: Visibility
}

export function createPoller({ tick, clock, visibility }: PollerDeps) {
  let timer: unknown
  let inFlight: Promise<void> | null = null
  let failures = 0
  let following = false

  const unsubscribe = visibility.onChange(() => {
    if (visibility.isHidden()) clock.clearTimeout(timer)
    else if (following && !inFlight) tick()
  })

  /** A single timer, so a manual retry never starts a second loop. */
  function schedule() {
    clock.clearTimeout(timer)
    if (!following || visibility.isHidden()) return
    // Twice as long after each consecutive failed read.
    timer = clock.setTimeout(tick, Math.min(POLL_MS * 2 ** failures, MAX_POLL_MS))
  }

  /** One read at a time: during one, its promise is returned. The next poll counts from its end. */
  function run(read: () => Promise<unknown>): Promise<void> {
    if (inFlight) return inFlight
    clock.clearTimeout(timer)
    inFlight = read().then(() => {}).finally(() => {
      inFlight = null
      schedule()
    })
    return inFlight
  }

  return {
    run,
    schedule,
    busy: () => inFlight !== null,
    succeeded: () => { failures = 0 },
    failed: () => { failures++ },
    /** Whether to poll again after a read, and on the tab becoming visible. */
    follow: (next: boolean) => { following = next },
    stop() {
      following = false
      unsubscribe()
      clock.clearTimeout(timer)
    },
  }
}
