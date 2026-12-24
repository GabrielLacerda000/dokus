<script setup lang="ts">
const { dark, toggle } = useTheme()
const { message } = useLiveMessage()
</script>

<template>
  <a class="skip-link" href="#main">Pular para o conteúdo</a>

  <div class="app">
    <aside class="sidebar" aria-label="Navegação principal">
      <NuxtLink class="brand" to="/" aria-label="Dokus — início">
        <span class="brand-mark" aria-hidden="true">Dk</span>
        <span><span class="brand-name">Dokus</span><span class="brand-tag">mesa de análise</span></span>
      </NuxtLink>
      <AppNav variant="side" />
      <div class="sidebar-foot">
        <BaseButton variant="ghost" class="theme-btn" :icon="dark ? 'sun' : 'moon'" :aria-pressed="dark" @click="toggle">
          {{ dark ? 'Tema claro' : 'Tema escuro' }}
        </BaseButton>
      </div>
    </aside>

    <header class="topbar">
      <NuxtLink class="brand" to="/" aria-label="Dokus — início">
        <span class="brand-mark" aria-hidden="true">Dk</span>
        <span class="brand-name">Dokus</span>
      </NuxtLink>
      <BaseButton variant="ghost" class="btn-icon" :icon="dark ? 'sun' : 'moon'" :aria-pressed="dark" :aria-label="dark ? 'Usar tema claro' : 'Usar tema escuro'" @click="toggle" />
    </header>

    <main id="main" class="main" tabindex="-1">
      <slot />
    </main>

    <AppNav variant="bottom" />
  </div>

  <ToastRegion />
  <p class="sr-only" aria-live="polite">{{ message }}</p>
</template>
