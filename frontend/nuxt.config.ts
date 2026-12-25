// https://nuxt.com/docs/api/configuration/nuxt-config
import tailwindcss from '@tailwindcss/vite'

// Applied before the app mounts, so the stored theme never flashes.
const themeScript = `(function(){var t=null;try{t=localStorage.getItem('dokus-theme')}catch(e){}
if(!t)t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
document.documentElement.setAttribute('data-theme',t)})()`

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  ssr: false,
  modules: ['@nuxt/icon', '@nuxt/fonts', '@nuxt/image'],
  css: ['~/assets/css/main.css'],
  components: [{ path: '~/components', pathPrefix: false }],
  app: {
    head: {
      htmlAttrs: { lang: 'pt-BR' },
      title: 'Dokus — inteligência documental',
      script: [{ innerHTML: themeScript }],
    },
  },
  fonts: {
    families: [
      { name: 'IBM Plex Sans', provider: 'google', weights: [400, 500, 600], global: true },
      { name: 'IBM Plex Serif', provider: 'google', weights: [400, 500], global: true },
      { name: 'IBM Plex Mono', provider: 'google', weights: [400, 500, 600], global: true },
    ],
  },
  vite: {
    plugins: [tailwindcss()],
    // The upload screen's sample buttons import files from the repository's sample set.
    server: { fs: { allow: ['../samples'] } },
  },
  nitro: {
    // Development only: forwards /api to FastAPI, so the backend needs no CORS.
    devProxy: {
      '/api': { target: 'http://localhost:8000/api', changeOrigin: true },
    },
  },
})
