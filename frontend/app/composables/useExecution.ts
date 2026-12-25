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

  async function load() {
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

  return { doc, error, lastPolledAt, reload: load }
}
