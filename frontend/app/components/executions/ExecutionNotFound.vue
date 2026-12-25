<template>
  <EmptyState class="sheet" icon="question" title="Execução não encontrada" title-tag="h1">
    Não existe uma execução com este endereço.
    <template #actions><BaseButton to="/documents" variant="secondary">Ver documentos</BaseButton></template>
  </EmptyState>
</template>
