// Every error message a person reads, one per code. No Nuxt imports.
import { formatLimit, formatSize } from '../utils/format'

/** The codes the API refuses with; the same list as `ErrorCode` in the backend. */
export const API_ERROR_CODES = [
  'unsupported_file_type',
  'file_too_large',
  'text_too_long',
  'pdf_unreadable',
  'pdf_without_text',
  'empty_text',
  'invalid_cursor',
  'document_not_found',
  'execution_not_found',
  'execution_in_progress',
  'result_not_ready',
  'not_awaiting_review',
  'invalid_corrections',
  'usage_budget_exhausted',
] as const

/** What goes wrong on this side, or without a code from the API. */
const CLIENT_ERROR_CODES = [
  'too_many_files',
  'empty_file',
  'upload_refused',
  'upload_busy',
  'upload_unconfirmed',
  'request_refused',
  'not_found',
  'state_changed',
  'unreachable',
  'sample_unavailable',
  'clipboard_blocked',
  'reason_too_short',
] as const

export const ERROR_CODES = [...API_ERROR_CODES, ...CLIENT_ERROR_CODES]

export type ApiErrorCode = typeof API_ERROR_CODES[number]
export type ErrorCode = ApiErrorCode | typeof CLIENT_ERROR_CODES[number]

/** What the API or a check knows about the case; a message does without what is missing. */
export interface ErrorParams {
  max_bytes?: number
  max_characters?: number
  /** The length of the Document's text. */
  characters?: number
  filename?: string
  size?: number
  count?: number
}

export interface Message {
  title: string
  text: string
}

const stateChanged: Message = { title: 'A execução mudou de estado', text: 'Ela já foi decidida ou ainda não chegou a este ponto.' }

// A code without an entry here does not type-check.
const MESSAGES: Record<ErrorCode, Message | ((params: ErrorParams) => Message)> = {
  unsupported_file_type: ({ filename }) => ({
    title: 'Formato não aceito',
    text: filename
      ? `“${filename}” não é PDF nem TXT. Exporte o documento como PDF com texto selecionável ou como TXT.`
      : 'O conteúdo não é um PDF nem um texto simples. Exporte o documento como PDF com texto selecionável ou como TXT em UTF-8.',
  }),
  file_too_large: ({ max_bytes, filename, size }) => {
    const limit = max_bytes ? `O limite é ${formatLimit(max_bytes)} por arquivo.` : 'O arquivo passa do tamanho máximo.'
    const found = filename && size ? `“${filename}” tem ${formatSize(size)}. ` : ''
    return { title: 'Arquivo acima do limite', text: `${found}${limit} Divida o documento ou reduza as imagens.` }
  },
  text_too_long: ({ characters, max_characters }) => {
    const count = (n: number) => n.toLocaleString('pt-BR')
    let found = 'O documento tem mais texto do que o Dokus analisa de uma vez.'
    if (max_characters) {
      found = characters
        ? `O documento tem ${count(characters)} caracteres e o limite é de ${count(max_characters)}.`
        : `${found} O limite é de ${count(max_characters)} caracteres.`
    }
    return { title: 'Texto longo demais', text: `${found} Envie uma parte menor.` }
  },
  pdf_unreadable: { title: 'PDF ilegível', text: 'O arquivo parece estar corrompido ou protegido. Gere o PDF de novo e reenvie.' },
  pdf_without_text: { title: 'PDF sem texto selecionável', text: 'Este PDF parece ser uma digitalização. O Dokus não faz OCR: envie um PDF com texto selecionável.' },
  empty_text: { title: 'Arquivo sem texto', text: 'O arquivo não tem nenhum texto. Confira se foi salvo corretamente.' },
  invalid_cursor: { title: 'Página não encontrada', text: 'A lista mudou. Recarregue a página.' },
  document_not_found: { title: 'Documento não encontrado', text: 'Este documento não existe. Abra a lista de documentos e escolha outro, ou envie o arquivo de novo.' },
  execution_not_found: { title: 'Execução não encontrada', text: 'Não existe uma execução com este endereço.' },
  execution_in_progress: { title: 'Já há uma execução em andamento', text: 'Este documento ainda está sendo processado ou aguarda revisão. Termine essa execução antes de reprocessar.' },
  result_not_ready: stateChanged,
  not_awaiting_review: stateChanged,
  invalid_corrections: { title: 'Não foi possível aprovar: correções inválidas', text: 'O que você digitou foi mantido. Ajuste e aprove de novo.' },
  usage_budget_exhausted: { title: 'Limite diário de uso atingido', text: 'O Dokus não inicia novas análises por enquanto: o limite das últimas 24 horas foi atingido. Documentos e resultados continuam disponíveis, e revisões podem ser concluídas. Volte mais tarde.' },

  too_many_files: ({ count }) => ({
    title: 'Envie um arquivo por vez',
    text: `${count ? `Você selecionou ${count} arquivos. ` : ''}O Dokus analisa um documento por execução.`,
  }),
  empty_file: ({ filename }) => ({
    title: 'Arquivo vazio',
    text: `${filename ? `“${filename}”` : 'O arquivo'} não tem conteúdo. Confira se o arquivo foi salvo corretamente.`,
  }),
  upload_refused: { title: 'Arquivo recusado', text: 'O servidor não aceitou este arquivo. Tente outro.' },
  upload_busy: { title: 'Envio não atendido agora', text: 'O servidor não atendeu o envio desta vez. Espere um pouco e envie o mesmo arquivo, sem recarregar a página, para não criar uma cópia.' },
  upload_unconfirmed: { title: 'Sem resposta: o arquivo pode ter chegado', text: 'Confira a lista de documentos. Se ele não estiver lá, envie o mesmo arquivo de novo, sem recarregar a página, para não criar uma cópia.' },
  request_refused: { title: 'Pedido não aceito', text: 'O servidor não aceitou este pedido. Recarregue a página e tente de novo.' },
  not_found: { title: 'Não encontrado', text: 'Este registro não existe.' },
  state_changed: stateChanged,
  unreachable: { title: 'Sem conexão com a API', text: 'Não foi possível falar com o servidor do Dokus. Confira se ele está no ar e tente de novo.' },
  sample_unavailable: { title: 'Exemplo indisponível', text: 'Não foi possível carregar o arquivo de exemplo. Recarregue a página e tente de novo.' },
  clipboard_blocked: { title: 'Não foi possível copiar', text: 'O navegador bloqueou a área de transferência nesta visualização.' },
  reason_too_short: { title: 'Motivo obrigatório', text: 'Descreva o motivo em pelo menos 5 caracteres. Ele fica registrado no histórico do documento.' },
}

export function messageFor(code: ErrorCode, params: ErrorParams = {}): Message {
  const message = MESSAGES[code]
  return typeof message === 'function' ? message(params) : message
}
