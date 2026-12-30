import { describeLimits, loadLimits, type Limits } from '~/logic/limits'

/** The server's limits, shared by the screens that upload or reprocess. */
export function useLimits() {
  const limits = useState<Limits | null>('limits', () => null)
  return {
    limits,
    described: computed(() => describeLimits(limits.value)),
    budgetExhausted: computed(() => !!limits.value?.budgetExhausted),
    load: () => loadLimits(api.getLimits, limits),
  }
}
