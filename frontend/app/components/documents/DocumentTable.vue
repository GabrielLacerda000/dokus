<script setup lang="ts">
import type { DocumentRecord } from '~~/shared/types/documents'

defineProps<{ documents: DocumentRecord[], loading?: boolean }>()
</script>

<template>
  <table class="data-table" :aria-busy="loading">
    <caption class="sr-only">{{ loading ? 'Carregando documentos' : 'Documentos enviados, do mais recente ao mais antigo' }}</caption>
    <thead>
      <tr><th scope="col">Arquivo</th><th scope="col">Tipo</th><th scope="col">Status da execução</th><th scope="col">Enviado em</th></tr>
    </thead>
    <tbody v-if="loading">
      <tr v-for="n in 4" :key="n">
        <td><span class="skel" style="width: 70%; height: 14px" /><span class="skel" style="width: 40%; margin-top: 8px" /></td>
        <td><span class="skel" style="width: 88px; height: 24px" /></td>
        <td><span class="skel" style="width: 120px; height: 24px" /></td>
        <td><span class="skel" style="width: 110px" /></td>
      </tr>
    </tbody>
    <tbody v-else>
      <tr v-for="d in documents" :key="d.id" class="is-link" @click="navigateTo(executionPath(d))">
        <td class="c-name">
          <button type="button" class="row-link">
            <span class="name od-truncate">{{ d.filename }}</span><span class="meta">{{ shortId(d.id) }} · {{ d.extension.toUpperCase() }}</span>
          </button>
        </td>
        <td class="c-type"><TypeBadge :doc="d" /></td>
        <td class="c-status">
          <div class="status-cell">
            <StatusBadge :status="d.status" />
            <span class="mini-steps" aria-hidden="true"><span v-for="s in d.steps" :key="s.key" :data-state="s.state" /></span>
          </div>
        </td>
        <td class="c-date col-date"><time :datetime="d.createdAt.toISOString()">{{ formatDateTime(d.createdAt) }}</time></td>
      </tr>
    </tbody>
  </table>
</template>
