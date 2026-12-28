import type { DocumentRecord, ExecutionStatus } from '~~/shared/types/documents'
import type { ApiError } from '~/api/errors'
import { asApiError } from '~/logic/common'

/**
 * What one screen reads about an Execution in the status it is for. An Execution found in any
 * other status is sent to that status's screen. A screen with nothing more to read leaves
 * `read` out.
 */
export function useDetail<T = never>(
  execution: { doc: Ref<DocumentRecord | undefined>, freshStatus: Ref<ExecutionStatus | undefined>, reload: () => Promise<void> },
  wanted: ExecutionStatus[],
  read?: (executionId: string) => Promise<T>,
) {
  const data = shallowRef<T>()
  const error = ref<ApiError | null>(null)
  const id = String(useRoute().params.id)

  async function load() {
    if (!read) return
    try {
      error.value = null
      data.value = await read(id)
    }
    catch (caught) {
      error.value = asApiError(caught)
      // Decided or changed since the Execution was read: read it again and leave.
      if (error.value.kind === 'conflict') await execution.reload()
    }
  }

  watch(execution.freshStatus, (status) => {
    if (!status) return
    if (!wanted.includes(status)) navigateTo(executionPath(execution.doc.value!), { replace: true })
    else if (!data.value) load()
  }, { immediate: true })

  return { data, error, load }
}
