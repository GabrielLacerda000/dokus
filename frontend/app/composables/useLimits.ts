import { describeLimits, loadLimits, type Limits } from '~/logic/limits'

/** The upload limits, shared by the upload screen and the dropzone. */
export function useLimits() {
  const limits = useState<Limits | null>('limits', () => null)
  return {
    limits,
    described: computed(() => describeLimits(limits.value)),
    load: () => loadLimits(api.getLimits, limits),
  }
}
