// Keeps the document list current: on every navigation, and while something can still change.
export default defineNuxtPlugin((nuxtApp) => {
  nuxtApp.hook('app:mounted', () => {
    const { refresh, poll } = nuxtApp.runWithContext(() => useDocuments()) as ReturnType<typeof useDocuments>
    poll()
    useRouter().afterEach((to, from) => { if (to.path !== from.path) refresh() })
  })
})
