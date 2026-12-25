// Keeps the document list current: on every navigation, and while something can still change.
export default defineNuxtPlugin((nuxtApp) => {
  nuxtApp.hook('app:mounted', () => {
    const { documents, listError, refresh } = nuxtApp.runWithContext(() => useDocuments()) as ReturnType<typeof useDocuments>
    const read = () => nuxtApp.runWithContext(refresh)
    async function tick() {
      if (listError.value || documents.value.some(isInProgress)) await read()
      setTimeout(tick, POLL_MS)
    }
    read()
    useRouter().afterEach((to, from) => { if (to.path !== from.path) read() })
    setTimeout(tick, POLL_MS)
  })
})
