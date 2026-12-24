<template>
  <section class="page">
    <EmptyState class="sheet" icon="question" title="Execução não encontrada" title-tag="h1">
      Os dados ainda são simulados e somem quando a página é recarregada.
      <template #actions><BaseButton to="/documents" variant="secondary">Ver documentos</BaseButton></template>
    </EmptyState>
  </section>
</template>
