import type { DocumentRecord } from '~~/shared/types/documents'
import type { ApiError } from '~/api/errors'

/** The execution named by the `[id]` route param, polled while it is pending or running. */
export function useExecution() {
  const id = String(useRoute().params.id)
  const cache = useState<Record<string, DocumentRecord>>('executions', () => ({}))
  const { announce } = useLiveMessage()

  const doc = computed(() => cache.value[id])
  const error = ref<ApiError | null>(null)
  const lastPolledAt = ref<Date>()
  let timer: ReturnType<typeof setTimeout> | undefined
  let gone = false
  let inFlight: Promise<void> | null = null

  /** One read at a time, so a manual retry never starts a second polling loop. */
  function load(): Promise<void> {
    inFlight ??= read().finally(() => { inFlight = null })
    return inFlight
  }

  async function read() {
    clearTimeout(timer)
    try {
      const next = await api.getExecution(id)
      if (gone) return
      const before = doc.value?.status
      cache.value = { ...cache.value, [id]: next }
      error.value = null
      lastPolledAt.value = new Date()
      if (before && before !== next.status) announce(`Execução: ${STATUSES[next.status].label.toLowerCase()}`)
    }
    catch (e) {
      if (gone) return
      error.value = asApiError(e)
      if (error.value.kind === 'not_found') return
    }
    // An unreachable API is retried too, so the screen recovers by itself.
    if (error.value || (doc.value && isInProgress(doc.value))) timer = setTimeout(load, POLL_MS)
  }

  onMounted(load)
  onBeforeUnmount(() => {
    gone = true
    clearTimeout(timer)
  })

  /** Unset until this screen has read the execution; the cached one may be out of date. */
  const freshStatus = computed(() => lastPolledAt.value && doc.value?.status)

  return { doc, error, lastPolledAt, freshStatus, reload: load }
}
