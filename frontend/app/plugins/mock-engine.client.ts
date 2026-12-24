import { POLL_MS } from '~/mocks/engine'

export default defineNuxtPlugin((nuxtApp) => {
  nuxtApp.hook('app:mounted', () => {
    const { poll } = nuxtApp.runWithContext(() => useDocuments()) as ReturnType<typeof useDocuments>
    setInterval(() => nuxtApp.runWithContext(poll), POLL_MS)
  })
})
