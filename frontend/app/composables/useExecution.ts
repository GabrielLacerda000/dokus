/** The execution named by the `[id]` route param. */
export function useExecution() {
  const route = useRoute()
  const { byExecution } = useDocuments()
  return computed(() => byExecution(String(route.params.id)))
}
