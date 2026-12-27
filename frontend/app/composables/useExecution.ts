import type { DocumentRecord } from '~~/shared/types/documents'
import type { ApiError } from '~/api/errors'
import { systemClock } from '~/logic/clock'
import { systemVisibility } from '~/logic/visibility'
import { createExecutionPolling } from '~/logic/executionPolling'

/** The execution named by the `[id]` route param, polled while it is pending or running. */
export function useExecution() {
  const id = String(useRoute().params.id)
  const cache = useState<Record<string, DocumentRecord>>('executions', () => ({}))
  const { announce } = useLiveMessage()

  const doc = computed({
    get: () => cache.value[id],
    set: (next) => { cache.value = { ...cache.value, [id]: next! } },
  })
  const error = ref<ApiError | null>(null)
  const lastPolledAt = ref<Date>()

  const { load, stop } = createExecutionPolling({
    id,
    getExecution: api.getExecution,
    state: { doc, error, lastPolledAt },
    announce,
    clock: systemClock,
    visibility: systemVisibility,
  })

  onMounted(load)
  onBeforeUnmount(stop)

  /** Unset until this screen has read the execution; the cached one may be out of date. */
  const freshStatus = computed(() => lastPolledAt.value && doc.value?.status)

  return { doc, error, lastPolledAt, freshStatus, reload: load }
}
